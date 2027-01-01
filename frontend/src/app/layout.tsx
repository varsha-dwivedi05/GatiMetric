import type { Metadata } from "next";
import "./globals.css";
import { ApiOfflineBanner } from "@/components/ApiOfflineBanner";
import { AppProvider } from "@/components/AuthContext";
import { AuthModal } from "@/components/AuthModal";
import { Footer } from "@/components/Footer";
import { Navbar } from "@/components/Navbar";

export const metadata: Metadata = {
  title: "GatiMetric — India Vehicle Carbon Intelligence",
  description:
    "Physics-backed & spec-only ML vehicle emissions estimator, CEA FY 2025–26 India grid-aware EV/Hybrid/CNG advisor, 2W/3W/LCV reference factors, and fleet ESG auditing with PDF reports.",
  icons: {
    icon: "/favicon.svg",
  },
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen flex flex-col font-sans antialiased">
        <AppProvider>
          <Navbar />
          <ApiOfflineBanner />
          <main className="flex-1">{children}</main>
          <Footer />
          <AuthModal />
        </AppProvider>
      </body>
    </html>
  );
}
