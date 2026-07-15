import type { Metadata } from "next";
import { AppShell } from "./components/AppShell";
import { DashboardProvider } from "./components/DashboardProvider";
import "./globals.css";

const deploymentUrl = process.env.DEPLOY_PRIME_URL ?? process.env.URL ?? "http://localhost:3000";

export const metadata: Metadata = {
  metadataBase: new URL(deploymentUrl),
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
      <body>
        <DashboardProvider><AppShell>{children}</AppShell></DashboardProvider>
      </body>
    </html>
  );
}
