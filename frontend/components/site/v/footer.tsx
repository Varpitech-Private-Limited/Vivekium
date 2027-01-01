/* eslint-disable @next/next/no-img-element */
// Converted verbatim from the owner's Vivekium Website Preview (2026-12-24). Keep it in step with that file.

import Link from "next/link";

export function SiteFooter() {
  return (
    <div className="vs">
      <footer className="foot"><div className="w"><div><span className="lp"><img alt="Vivekium" src="/brand/vivekium-logo.png" loading="lazy" decoding="async" /></span><p>Acquire Human Intelligence. Autonomously.</p><p className="adr"><b>Varpitech Private Limited</b><br />13th Floor, Building No. 9,<br />Raheja Mindspace, Madhapur,<br />Hyderabad, Telangana 500081</p></div><div><b>Product</b><Link href="/why">Why and How</Link><Link href="/report">V-HINT Analysis</Link><Link href="/pricing">Pricing</Link><Link href="/#faq">FAQ</Link></div><div><b>Company</b><Link href="/company">Varpitech</Link><Link href="/humalligence">Humalligence Lab</Link><Link href="/insights">Insights</Link><Link href="/company#contact">Contact</Link><Link href="/demo">Book Demo</Link></div><div><b>Legal</b><Link href="/privacy">Privacy and Refund Policy</Link><Link href="/terms">Terms</Link><p style={{paddingTop: "10px"}}>© 2026 Varpitech Private Limited</p></div></div></footer>
    </div>
  );
}
