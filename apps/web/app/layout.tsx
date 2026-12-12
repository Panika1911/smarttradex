import "./globals.css";
import type { Metadata } from "next";
import { Toaster } from "@/components/ui";

export const metadata: Metadata = {
  title: "SmartTradeX — Trade Smarter. Understand More. Risk Better.",
  description: "AI-powered trading intelligence and paper-trading platform (academic prototype).",
};

// Applies the saved theme before paint (dark by default).
const themeScript = `try{var t=localStorage.getItem('stx_theme')||'dark';if(t==='dark')document.documentElement.classList.add('dark')}catch(e){document.documentElement.classList.add('dark')}`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: themeScript }} /></head>
      <body className="min-h-screen antialiased">
        {children}
        <Toaster />
      </body>
    </html>
  );
}
