
import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: {
    default: "Krikbuzz Live | Live Cricket Centre",
    template: "%s | Krikbuzz Live",
  },
  description:
    "Follow live cricket scores, ball-by-ball updates, AI commentary, match predictions and fan discussions on Krikbuzz Live.",
  applicationName: "Krikbuzz Live",
  keywords: [
    "Krikbuzz Live",
    "Live Cricket",
    "Live Cricket Score",
    "Ball by Ball Commentary",
    "AI Cricket Commentary",
  ],
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
