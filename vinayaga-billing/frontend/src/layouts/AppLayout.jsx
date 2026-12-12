import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  BarChart3,
  Building2,
  ChevronDown,
  Contact,
  FileSpreadsheet,
  FileText,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Package,
  Receipt,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { CompanyProvider, useCompany } from "../auth/CompanyContext";

const NAV = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/invoices", label: "Invoices", icon: FileText },
  { to: "/payments", label: "Payments", icon: Wallet },
  { to: "/estimates", label: "Estimates", icon: FileSpreadsheet },
  { to: "/credit-notes", label: "Credit Notes", icon: Receipt },
  { to: "/expenses", label: "Expenses", icon: Wallet },
  { to: "/reports", label: "Reports", icon: BarChart3 },
  { to: "/customers", label: "Customers", icon: Contact },
  { to: "/products", label: "Products", icon: Package },
  { to: "/settings/company", label: "Company settings", icon: Building2, roles: ["admin"] },
  { to: "/settings/users", label: "Users", icon: Users, roles: ["admin"] },
];

function Brand() {
  const { company } = useCompany();
  return (
    <div className="flex items-center gap-3 px-4 h-16 border-b border-slate-200">
      {company?.logo ? (
        <img src={company.logo} alt="" className="h-9 w-9 rounded object-contain" />
      ) : (
        <div className="h-9 w-9 rounded-lg bg-brand-600 text-white flex items-center justify-center">
          <Receipt size={20} />
        </div>
      )}
      <div className="min-w-0">
        <div className="text-sm font-semibold truncate">{company?.name || "Vinayaga Billing"}</div>
        <div className="text-xs text-slate-500">Billing &amp; Invoices</div>
      </div>
    </div>
  );
}

function Sidebar({ onNavigate }) {
  const { user } = useAuth();
  return (
    <nav aria-label="Main" className="flex-1 p-3 space-y-1">
      {NAV.filter((n) => !n.roles || n.roles.includes(user.role)).map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium ${
              isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:bg-slate-100"
            }`
          }
        >
          <Icon size={18} /> {label}
        </NavLink>
      ))}
    </nav>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const signOut = async () => {
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="relative">
      <button
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="flex items-center gap-2 rounded-lg px-2 py-1.5 hover:bg-slate-100"
      >
        <span className="h-8 w-8 rounded-full bg-brand-100 text-brand-700 flex items-center justify-center text-sm font-semibold">
          {(user.full_name || user.email)[0].toUpperCase()}
        </span>
        <span className="hidden sm:block text-left">
          <span className="block text-sm font-medium leading-tight">{user.full_name || user.email}</span>
          <span className="block text-xs text-slate-500 leading-tight">
            {user.role === "admin" ? "Administrator" : "Billing Staff"}
          </span>
        </span>
        <ChevronDown size={16} className="text-slate-400" />
      </button>
      {open && (
        <div role="menu" className="absolute right-0 mt-2 w-52 bg-white border border-slate-200 rounded-lg shadow-lg py-1 z-30">
          <button
            role="menuitem"
            className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50"
            onClick={() => { setOpen(false); navigate("/account/password"); }}
          >
            <KeyRound size={16} /> Change password
          </button>
          <button role="menuitem" className="w-full flex items-center gap-2 px-3 py-2 text-sm hover:bg-slate-50" onClick={signOut}>
            <LogOut size={16} /> Sign out
          </button>
        </div>
      )}
    </div>
  );
}

export default function AppLayout() {
  const [drawer, setDrawer] = useState(false);
  return (
    <CompanyProvider>
      <div className="min-h-screen lg:flex">
        <aside className="hidden lg:flex w-64 shrink-0 flex-col bg-white border-r border-slate-200">
          <Brand />
          <Sidebar />
        </aside>

        {drawer && (
          <div className="fixed inset-0 z-40 lg:hidden">
            <div className="absolute inset-0 bg-slate-900/40" onClick={() => setDrawer(false)} />
            <aside className="relative w-64 h-full bg-white flex flex-col">
              <button aria-label="Close menu" className="absolute right-2 top-4 p-1" onClick={() => setDrawer(false)}>
                <X size={20} />
              </button>
              <Brand />
              <Sidebar onNavigate={() => setDrawer(false)} />
            </aside>
          </div>
        )}

        <div className="flex-1 min-w-0 flex flex-col">
          <header className="h-16 bg-white border-b border-slate-200 flex items-center justify-between px-4">
            <button aria-label="Open menu" className="lg:hidden p-2 -ml-2" onClick={() => setDrawer(true)}>
              <Menu size={22} />
            </button>
            <div className="flex-1" />
            <UserMenu />
          </header>
          <main className="flex-1 p-4 sm:p-6 max-w-5xl w-full mx-auto">
            <Outlet />
          </main>
        </div>
      </div>
    </CompanyProvider>
  );
}