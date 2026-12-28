from dataclasses import dataclass, field

import pulumi
import pulumi_cloudflare as cloudflare

config = pulumi.Config("site")
zone = config.require_secret("zone_id")
account_id = config.require_secret("account_id")
domain_name = config.require("domain_name")


@dataclass
class StaticSiteConfig:
    resource_name: str = "site"
    site_name: str = "personal-site"
    build_config: cloudflare.PagesProjectBuildConfigArgsDict = field(
        default_factory=lambda: {
            "build_caching": False,
            "build_command": "ls -la",
            "destination_dir": "/html",
            "root_dir": "/",
        }
    )
    repo_name: str = "site"
    domain_name: str = domain_name


def pages_project(config: StaticSiteConfig):
    return cloudflare.PagesProject(
        f"{config.resource_name}-pages-project",
        account_id=account_id,
        name=config.site_name,
        build_config=config.build_config,
        production_branch="main",
        source={
            "config": {
                "deployments_enabled": True,
                "pr_comments_enabled": True,
                "production_branch": "main",
                "production_deployments_enabled": True,
                "repo_name": config.repo_name,
                "owner": "EdwardSalkeld",
            },
            "type": "github",
        },
    )


def static_site(config: StaticSiteConfig):
    pages_projects = pages_project(config)
    cloudflare.PagesDomain(
        f"{config.resource_name}-pages-domain",
        account_id=account_id,
        project_name=pages_projects.name,
        name=config.domain_name,
    )
    cloudflare.DnsRecord(
        f"{config.resource_name}-pages-dns",
        name=config.domain_name,
        proxied=True,
        ttl=1,
        type="CNAME",
        content=pages_projects.domains[0],
        zone_id=zone,
    )


def fastmail_dns():
    for record_id, target, priority in [
        ("mail-mx-primary", "in1-smtp.messagingengine.com", 10),
        ("mail-mx-secondary", "in2-smtp.messagingengine.com", 20),
    ]:
        cloudflare.DnsRecord(
            record_id,
            name=domain_name,
            proxied=False,
            ttl=1,
            type="MX",
            content=target,
            priority=priority,
            zone_id=zone,
        )

    cloudflare.DnsRecord(
        "mail-spf",
        name=domain_name,
        proxied=False,
        ttl=1,
        type="TXT",
        content='"v=spf1 include:spf.messagingengine.com -all"',
        zone_id=zone,
    )

    # DKIM must be DNS-only or Cloudflare proxying breaks the lookups
    for n in (1, 2, 3):
        cloudflare.DnsRecord(
            f"mail-dkim-fm{n}",
            name=f"fm{n}._domainkey.{domain_name}",
            proxied=False,
            ttl=1,
            type="CNAME",
            content=f"fm{n}.{domain_name}.dkim.fmhosted.com",
            zone_id=zone,
        )

    # p=none is monitoring mode; tighten to quarantine/reject once reports look clean
    cloudflare.DnsRecord(
        "mail-dmarc",
        name=f"_dmarc.{domain_name}",
        proxied=False,
        ttl=1,
        type="TXT",
        content=f'"v=DMARC1; p=none; rua=mailto:billy@{domain_name}"',
        zone_id=zone,
    )


fastmail_dns()


def dnssec():
    # Signing alone changes nothing for resolvers: validation starts only once
    # the DS record below is published at the registrar
    zone_dnssec = cloudflare.ZoneDnssec(
        "zone-dnssec",
        zone_id=zone,
        status="active",
    )
    pulumi.export("dnssec_status", zone_dnssec.status)
    pulumi.export("dnssec_ds", zone_dnssec.ds)
    pulumi.export("dnssec_key_tag", zone_dnssec.key_tag)
    pulumi.export("dnssec_algorithm", zone_dnssec.algorithm)
    pulumi.export("dnssec_digest_type", zone_dnssec.digest_type)
    pulumi.export("dnssec_digest", zone_dnssec.digest)


dnssec()


def hsts():
    # No includeSubDomains, and so no preload: a name added to the zone later
    # would be forced to HTTPS for a year. Only proxied names get the header.
    cloudflare.ZoneSetting(
        "zone-hsts",
        zone_id=zone,
        setting_id="security_header",
        value={
            "strict_transport_security": {
                "enabled": True,
                "max_age": 31536000,
                "include_subdomains": False,
                "preload": False,
            },
        },
    )


hsts()


# main personal site
personal = StaticSiteConfig()
personal.build_config = {
    "build_caching": True,
    "build_command": "hugo",
    "destination_dir": "/public",
    "root_dir": "/hugo-site",
}
static_site(personal)

# liff archive sub site
liff_config = StaticSiteConfig()
liff_config.resource_name = "liff"
liff_config.site_name = "liff-archive"
liff_config.repo_name = "liff-archive"
liff_config.domain_name = f"liff.{domain_name}"
liff_config.build_config = {
    "build_caching": False,
    "build_command": "make ci-build",
    "destination_dir": "/hugo/public",
    "root_dir": "/",
}
static_site(liff_config)

arcade = StaticSiteConfig(
    resource_name="arcade",
    site_name="salkeld-arcade",
    repo_name="arcade",
    domain_name=f"game.{domain_name}",
    build_config={
        "build_caching": False,
        "build_command": "node build.mjs",
        "destination_dir": "/dist",
        "root_dir": "/",
    },
)
static_site(arcade)


def homecloud_buckets():
    # Homecloud's docs/setup.md lists what the app and its Worker expect here.
    # Location only applies when a bucket is created, so a later difference must
    # not replace the bucket.
    files = cloudflare.R2Bucket(
        "homecloud-files",
        account_id=account_id,
        name="homecloud-files",
        location="weur",
        opts=pulumi.ResourceOptions(protect=True, ignore_changes=["location"]),
    )
    cloudflare.R2BucketCors(
        "homecloud-files-cors",
        account_id=account_id,
        bucket_name=files.name,
        rules=[
            {
                "id": "browser-uploads",
                "allowed": {
                    "origins": ["https://files.alcachofa.faith"],
                    "methods": ["PUT"],
                    "headers": ["content-type", "if-none-match"],
                },
                "max_age_seconds": 3600,
            }
        ],
    )

    shared = cloudflare.R2Bucket(
        "homecloud-shared",
        account_id=account_id,
        name="homecloud-shared",
        location="weur",
        opts=pulumi.ResourceOptions(ignore_changes=["location"]),
    )
    # A backstop: the app deletes expired copies, and none lasts over 30 days
    cloudflare.R2BucketLifecycle(
        "homecloud-shared-lifecycle",
        account_id=account_id,
        bucket_name=shared.name,
        rules=[
            {
                "id": "clear-temporary-links",
                "enabled": True,
                "conditions": {"prefix": "temp/"},
                "delete_objects_transition": {
                    "condition": {"type": "Age", "max_age": 90 * 24 * 60 * 60}
                },
            }
        ],
    )


homecloud_buckets()


def example_site():
    # A demo site that runs on Falcon, in EdwardSalkeld/lab. DNS-only, so that
    # Falcon can get its certificate over HTTP.
    hostname = f"example.{domain_name}"
    cloudflare.DnsRecord(
        "example-site-dns",
        name=hostname,
        proxied=False,
        ttl=300,
        type="CNAME",
        content="falcon.alcachofa.faith",
        zone_id=zone,
    )

    media = cloudflare.R2Bucket(
        "example-site-media",
        account_id=account_id,
        name="example-site-media",
        location="weur",
        opts=pulumi.ResourceOptions(protect=True, ignore_changes=["location"]),
    )
    cloudflare.R2BucketCors(
        "example-site-media-cors",
        account_id=account_id,
        bucket_name=media.name,
        rules=[
            {
                "id": "browser-uploads",
                "allowed": {
                    "origins": [f"https://{hostname}"],
                    "methods": ["PUT"],
                    "headers": ["content-type"],
                },
                "max_age_seconds": 3600,
            }
        ],
    )


example_site()
