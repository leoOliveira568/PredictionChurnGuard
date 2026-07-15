import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import { AppShell } from "./components/AppShell";
import { DashboardProvider } from "./components/DashboardProvider";
import "./globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export const metadata: Metadata = {
  title: { default: "ChurnGuard — Retention Intelligence", template: "%s · ChurnGuard" },
  description: "Dashboard executivo para priorização de clientes com risco de churn.",
  icons: { icon: "/favicon.svg", shortcut: "/favicon.svg" },
  openGraph: {
    title: "ChurnGuard — Customer Churn Prediction",
    description: "Retention intelligence para transformar risco de churn em ação.",
    images: ["/churnguard-social-card.png"],
  },
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="pt-BR">
      <body className={`${geistSans.variable} ${geistMono.variable}`}>
        <DashboardProvider><AppShell>{children}</AppShell></DashboardProvider>
      </body>
    </html>
  );
}
