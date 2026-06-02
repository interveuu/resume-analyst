import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Interveuu — Smart CV Analyzer",
  description:
    "AI-powered candidate screening. Upload CVs and a job description to get intelligent, ranked evaluations with detailed skill breakdowns.",
  keywords: [
    "CV analyzer",
    "AI recruiting",
    "candidate screening",
    "resume scanner",
    "hiring tool",
  ],
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&family=Outfit:wght@400;500;600;700&display=swap"
          rel="stylesheet"
        />
      </head>
      <body>{children}</body>
    </html>
  );
}
