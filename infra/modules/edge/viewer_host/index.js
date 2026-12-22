// CloudFront Function, viewer request, on page and API requests (V-51).
// 1. www.<apex> answers 301 to the apex with the same path and query.
// 2. Every other request carries the host the viewer asked for in
//    x-viewer-host, overwriting any value the viewer sent. The origin request
//    policy drops Host, and the web proxy (frontend/proxy.ts) needs it to keep
//    sign-in on vivekium.com and the product on app.vivekium.com. The API
//    (backend/app/core/admin_host.py) refuses staff sessions off the staff host
//    by it.
function handler(event) {
  var request = event.request;
  var host = request.headers.host ? request.headers.host.value.toLowerCase() : "";
  if (host.indexOf("www.") === 0) {
    var query = [];
    for (var key in request.querystring) {
      var entry = request.querystring[key];
      var values = entry.multiValue ? entry.multiValue : [entry];
      for (var i = 0; i < values.length; i++) {
        query.push(values[i].value === "" ? key : key + "=" + values[i].value);
      }
    }
    return {
      statusCode: 301,
      statusDescription: "Moved Permanently",
      headers: {
        location: {
          value: "https://" + host.slice(4) + request.uri + (query.length ? "?" + query.join("&") : ""),
        },
      },
    };
  }
  request.headers["x-viewer-host"] = { value: host };
  return request;
}
