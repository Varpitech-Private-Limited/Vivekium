// CloudFront origin-request handler. Origin access control signs requests to a
// Lambda function URL with SigV4, which needs the payload hash, and browsers do
// not send it. Bodies arrive base64 encoded (include_body).
import { createHash } from "node:crypto";

export const handler = async (event) => {
  const request = event.Records[0].cf.request;
  const body = request.body;

  if (body?.inputTruncated) {
    return { status: "413", statusDescription: "Payload Too Large" };
  }
  if (!body?.data) {
    return request;
  }

  const bytes = Buffer.from(body.data, body.encoding === "base64" ? "base64" : "utf8");
  const hash = createHash("sha256").update(bytes).digest("hex");
  request.headers["x-amz-content-sha256"] = [{ key: "x-amz-content-sha256", value: hash }];
  return request;
};
