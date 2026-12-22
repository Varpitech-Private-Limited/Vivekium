// CloudFront Function, viewer response, on every path: search engines are told
// not to index the staff host (admin.<apex>), its scripts and files included.
// CloudFront does not run it on an origin answer of 400 or above; the web proxy
// (frontend/proxy.ts) sets the same header on the pages' own 404s.
function handler(event) {
  var host = event.request.headers.host ? event.request.headers.host.value.toLowerCase() : "";
  var response = event.response;
  if (host.indexOf("admin.") === 0) {
    response.headers["x-robots-tag"] = { value: "noindex, nofollow" };
  }
  return response;
}
