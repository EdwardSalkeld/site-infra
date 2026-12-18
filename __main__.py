from dataclasses import dataclass, field
from pathlib import Path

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

# Each game deploys independently. Only the Worker owns the shared hostname.
games = {
    "minigolf": StaticSiteConfig(
        resource_name="minigolf",
        site_name="salkeld-minigolf",
        repo_name="minigolf",
        build_config={
            "build_caching": False,
            "build_command": "node --test && node build.mjs",
            "destination_dir": "/dist",
            "root_dir": "/",
        },
    ),
    "carpark": StaticSiteConfig(
        resource_name="carpark",
        site_name="salkeld-carpark",
        repo_name="carpark",
        build_config={
            "build_caching": False,
            "build_command": "node --test engine.test.js && mkdir -p public && cp index.html engine.js game.js public/",
            "destination_dir": "/public",
            "root_dir": "/",
        },
    ),
    "golden-key": StaticSiteConfig(
        resource_name="golden-key",
        site_name="salkeld-golden-key",
        repo_name="golden-key",
        build_config={
            "build_caching": False,
            "build_command": "node build.mjs && mkdir -p public && cp index.html FONT-LICENSE.txt public/",
            "destination_dir": "/public",
            "root_dir": "/",
        },
    ),
}
origins = {slug: pages_project(game).subdomain for slug, game in games.items()}
router = cloudflare.WorkersScript(
    "game-router",
    account_id=account_id,
    script_name="salkeld-game",
    main_module="game-router.mjs",
    content=Path(__file__).with_name("game-router.mjs").read_text(encoding="utf-8"),
    compatibility_date="2025-12-01",
    bindings=[
        {
            "name": "GAMES",
            "type": "plain_text",
            "text": pulumi.Output.json_dumps(origins),
        }
    ],
)
cloudflare.WorkersCustomDomain(
    "game-domain",
    account_id=account_id,
    zone_id=zone,
    hostname=f"game.{domain_name}",
    service=router.script_name,
)
