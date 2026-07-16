"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useDashboardData } from "./DashboardProvider";

const navigation = [
  { href: "/", index: "01", label: "Visão executiva" },
  { href: "/customers", index: "02", label: "Clientes em risco" },
  { href: "/simulator", index: "03", label: "Simulador de perfil" },
  { href: "/strategy", index: "04", label: "Campanhas" },
  { href: "/model", index: "05", label: "Laboratório do modelo" },
  { href: "/experiments", index: "06", label: "Experimentos" },
  { href: "/monitoring", index: "07", label: "Monitoramento" },
];

const titles: Record<string, string> = Object.fromEntries(
  navigation.map((item) => [item.href, item.label]),
);

function normalizePathname(pathname: string): string {
  const withoutTrailingSlash = pathname.replace(/\/+$/, "");
  return withoutTrailingSlash || "/";
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const currentPath = normalizePathname(pathname);
  const { data, loading } = useDashboardData();

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <Link className="brand" href="/" aria-label="ChurnGuard — início">
          <span className="brand-mark">CG</span>
          <span><b>ChurnGuard</b><small>Retention intelligence</small></span>
        </Link>
        <nav className="side-nav" aria-label="Navegação principal">
          {navigation.map((item) => {
            const active = currentPath === item.href;
            return (
              <Link
                aria-current={active ? "page" : undefined}
                className={active ? "active" : ""}
                href={item.href}
                key={item.href}
              >
                <span>{item.index}</span>{item.label}
              </Link>
            );
          })}
        </nav>
        <div className="sidebar-foot">
          <span className="status-dot" />
          <div><b>Dados sincronizados</b><small>{data ? `${data.data_contract.cohort_rows.toLocaleString("pt-BR")} perfis históricos` : "Carregando base"}</small></div>
        </div>
      </aside>
      <div className="app-main">
        <header className="app-topbar">
          <div><span>CHURNGUARD /</span><strong>{titles[currentPath] ?? "Analytics"}</strong></div>
          <div className="topbar-meta"><span className={loading ? "pulse" : ""} />{data?.project.model ?? "Carregando modelo"} · OOF</div>
        </header>
        {children}
      </div>
    </div>
  );
}
