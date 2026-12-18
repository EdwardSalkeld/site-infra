// Each game owns one path segment. The origin always comes from Pulumi.
export default {
  async fetch(request, env) {
    if (request.method !== "GET" && request.method !== "HEAD") {
      return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
    }
    const url = new URL(request.url);
    const [, slug, ...path] = url.pathname.split("/");
    const games = JSON.parse(env.GAMES);
    if (!Object.hasOwn(games, slug)) {
      return new Response("Game not found", { status: 404 });
    }

    // Carpark loads scripts relative to its document URL.
    if (slug === "carpark" && path.length === 0) {
      url.pathname += "/";
      return Response.redirect(url, 308);
    }

    const origin = new URL("https://" + games[slug]);
    origin.pathname = "/" + path.join("/");
    origin.search = url.search;
    return fetch(origin, { method: request.method });
  },
};
