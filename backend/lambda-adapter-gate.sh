#!/bin/sh
# Installed as /opt/extensions/lambda-adapter. Lambda starts every file in
# /opt/extensions in every function that runs this image, and the Lambda Web
# Adapter has no switch to stay off: once started it becomes the function's
# runtime client. That is right for the api function (uvicorn) and wrong for
# the worker, whose runtime client is awslambdaric; two clients cannot share a
# function.
#
# So the adapter starts only where its port is configured (AWS_LWA_PORT, set on
# the api function alone). Anywhere else this registers as an idle extension,
# the same two calls the adapter itself makes (no events, then wait), so the
# function's init completes. Outside Lambda nothing runs /opt/extensions.
set -eu

if [ -n "${AWS_LWA_PORT:-}" ]; then
  exec /opt/lambda-adapter/lambda-adapter
fi

extension_api="http://${AWS_LAMBDA_RUNTIME_API}/2020-01-01/extension"
id="$(curl -sSf -D - -o /dev/null -X POST "${extension_api}/register" \
  -H 'Lambda-Extension-Name: lambda-adapter' -d '{"events":[]}' \
  | tr -d '\r' | awk -F': ' 'tolower($1) == "lambda-extension-identifier" { print $2 }')"
[ -n "$id" ] || { echo "lambda-adapter gate: registration returned no identifier" >&2; exit 1; }
exec curl -sSf -o /dev/null "${extension_api}/event/next" -H "Lambda-Extension-Identifier: ${id}"
