import type { Metadata, Viewport } from "next";
import { Figtree, Geist_Mono, Outfit } from "next/font/google";

import "./globals.css";
import { ChunkRecovery } from "@/components/chunk-recovery";
import { SessionProvider } from "@/components/session-provider";
import { ThemeProvider } from "@/lib/theme-provider";
import { THEME_INIT_SCRIPT } from "@/lib/theme-storage";
import { ToastProvider } from "@/components/ui/toast";
import {
  LANDING_TITLE,
  SITE_DESCRIPTION,
  SITE_NAME,
  SITE_URL,
} from "@/lib/site";

/**
 * The faces every route needs (owner brief 2026-12-24, DESIGN.md section 3).
 *
 *  - Figtree is the text face: body, navigation, forms, tables, reports and
 *    marketing copy. `body` carries it.
 *  - Outfit is the heading face: every h1 to h6 and the display roles.
 *  - Geist Mono carries reference codes, identifiers and code, nothing else.
 *
 * All are variable fonts under the SIL Open Font License 1.1. next/font
 * downloads them at BUILD time and serves them from this origin, so the CSP's
 * `font-src 'self'` holds, and it emits a metric-matched fallback face.
 */
const sans = Figtree({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-sans",
});

const heading = Outfit({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-display",
});

const mono = Geist_Mono({
  subsets: ["latin"],
  display: "swap",
  variable: "--font-mono",
});

export const metadata: Metadata = {
  /**
   * The canonical origin, stated once. Every relative `alternates.canonical`
   * and every relative Open Graph URL in the tree is resolved against this, so
   * a page declares its path and never its host. The canonical domain is
   * vivekium.com (register I-35); older product domains are not the
   * product's address and both have appeared in this tree before.
   */
  metadataBase: new URL(SITE_URL),
  title: {
    default: LANDING_TITLE,
    template: "%s | Vivekium",
  },
  description: SITE_DESCRIPTION,
  applicationName: SITE_NAME,
  // NO `icons` BLOCK, DELIBERATELY. It used to name three raster files that
  // were the previous logo, so every tab flew the old name's initials. They
  // are generated now by `app/icon.tsx` and `app/apple-icon.tsx`, which the
  // App Router discovers by filename and links automatically. Naming them
  // here as well would pin the OLD urls and win.
  openGraph: {
    type: "website",
    siteName: SITE_NAME,
    url: "/",
    // The same title and description the home page states, from `lib/site`,
    // so a page that inherits this card and the home page describe the
    // product in one sentence rather than two.
    title: LANDING_TITLE,
    description: SITE_DESCRIPTION,
    // No `images` entry here on purpose. `app/opengraph-image.tsx` generates
    // the card, and file-based metadata takes precedence over this object in
    // Next, so a path written here would either be ignored or would have to
    // name a file that does not exist in `public/`. There is no shipped og
    // asset, and inventing a path to one is how a card renders blank.
  },
  twitter: {
    card: "summary_large_image",
    title: LANDING_TITLE,
    description: SITE_DESCRIPTION,
    // `twitter:image` is deliberately absent for the same reason: X falls back
    // to og:image, which the generated card supplies.
  },
};

export const viewport: Viewport = {
  themeColor: [
    // The browser chrome matches the page: white, or ink in the dark theme.
    { media: "(prefers-color-scheme: light)", color: "#FFFFFF" },
    { media: "(prefers-color-scheme: dark)", color: "#060E36" },
  ],
  width: "device-width",
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      className={`${sans.variable} ${heading.variable} ${mono.variable}`}
      suppressHydrationWarning
    >
      <head>
        {/* Sets the dark class before first paint; the class is the one hydration difference. */}
        <script dangerouslySetInnerHTML={{ __html: THEME_INIT_SCRIPT }} />
      </head>
      <body className="min-h-screen font-sans antialiased">
        {/* Recovers a tab whose chunks were invalidated by a server restart. */}
        <ChunkRecovery />
        <ThemeProvider>
          <SessionProvider>
            <ToastProvider>{children}</ToastProvider>
          </SessionProvider>
        </ThemeProvider>
      </body>
    </html>
  );
}
