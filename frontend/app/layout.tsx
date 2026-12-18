import type { Metadata } from 'next';
import { Inter, Outfit } from 'next/font/google';
import './globals.css';
import { AuthProvider } from '@/context/AuthContext';
import { ThemeProvider } from '@/context/ThemeContext';
import { THEME_STORAGE_KEY } from '@/lib/theme';
import { getSkin } from '@/lib/skin';
import { SkinProvider } from '@/context/SkinContext';
import Snowfall from '@/components/Snowfall';
import ChristmasFooter from '@/components/ChristmasFooter';
import Navbar from '@/components/Navbar';
import HoverReset from '@/components/HoverReset';
import { Analytics } from '@vercel/analytics/next';

const inter = Inter({
  subsets: ['latin'],
  variable: '--font-inter',
  display: 'swap',
});

const outfit = Outfit({
  subsets: ['latin'],
  variable: '--font-outfit',
  display: 'swap',
});

const SITE_TITLE = "Zach's Organized Runs";
const SITE_DESCRIPTION = 'Basketball run organizer';
// Link-preview image (iMessage, etc.): the court backdrop normally, the crowned ball under the
// Christmas skin. Next fills in the site origin from Vercel's production URL.
const PREVIEW_IMAGE =
  getSkin() === 'christmas'
    ? {
        url: '/images/christmas/og-christmas.jpg',
        width: 1200,
        height: 1200,
        alt: 'Basketball with a crown and Santa hat',
      }
    : {
        url: '/images/og-preview.jpg',
        width: 1200,
        height: 1200,
        alt: 'Outdoor basketball court at sunset',
      };

export const metadata: Metadata = {
  title: SITE_TITLE,
  description: SITE_DESCRIPTION,
  openGraph: { title: SITE_TITLE, description: SITE_DESCRIPTION, images: [PREVIEW_IMAGE] },
  twitter: { card: 'summary_large_image', images: [PREVIEW_IMAGE.url] },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  // THEME env var on Vercel; 'christmas' swaps in the seasonal skin (always dark)
  const skin = getSkin();
  const christmas = skin === 'christmas';

  return (
    <html
      lang="en"
      className={`${inter.variable} ${outfit.variable}`}
      data-skin={christmas ? 'christmas' : undefined}
      suppressHydrationWarning
    >
      <head>
        {/* Applies the stored theme before first paint, otherwise light-mode users get a
            dark flash on every navigation. Skipped for the dark-only Christmas skin. */}
        {!christmas && (
          <script
            dangerouslySetInnerHTML={{
              __html: `try{if(localStorage.getItem('${THEME_STORAGE_KEY}')==='light'){document.documentElement.classList.add('light')}}catch(e){}`,
            }}
          />
        )}
      </head>
      <body className="bg-court-950 font-sans text-zinc-100">
        {/* Ambient court backdrop: fixed texture + orange glow behind all content */}
        <div aria-hidden className="pointer-events-none fixed inset-0 -z-10">
          {christmas ? (
            <>
              {/* Christmas court photo: smaller file on phones */}
              <div
                className="absolute inset-0 bg-cover bg-top sm:hidden"
                style={{ backgroundImage: "url('/images/christmas/xmas-bg-mobile.webp')" }}
              />
              <div
                className="absolute inset-0 hidden bg-cover bg-top sm:block"
                style={{ backgroundImage: "url('/images/christmas/xmas-bg.webp')" }}
              />
              <div className="absolute inset-0 bg-gradient-to-b from-court-950/45 via-court-950/70 to-court-950/90" />
              <Snowfall />
            </>
          ) : (
            <>
              <div
                className="ambient-texture absolute inset-0 bg-cover bg-center"
                style={{ backgroundImage: "url('/images/bg-texture.jpg')" }}
              />
              <div className="absolute inset-0 bg-gradient-to-b from-court-950/70 via-court-950/90 to-court-950" />
              <div className="absolute -top-40 left-1/2 h-[520px] w-[820px] -translate-x-1/2 rounded-full bg-ember-500/10 blur-[140px]" />
            </>
          )}
        </div>

        <SkinProvider skin={skin}>
          <ThemeProvider>
            <AuthProvider>
              <HoverReset />
              <Navbar />
              <main className="min-h-screen">{children}</main>
              {christmas && <ChristmasFooter />}
            </AuthProvider>
          </ThemeProvider>
        </SkinProvider>
        <Analytics />
      </body>
    </html>
  );
}
