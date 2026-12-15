# Google SMTP relay: connection check, 2026-12-15

**Measurement.** From a developer laptop, not from production egress. No sign-in and no mail sent.

`smtp-relay.gmail.com:587` with EHLO `vivekium.com`: `EHLO 250`, STARTTLS offered, `220`, TLSv1.3 with the certificate verified by the default context.

Not shown: that the relay accepts mail from the production address, or that any message is delivered.
