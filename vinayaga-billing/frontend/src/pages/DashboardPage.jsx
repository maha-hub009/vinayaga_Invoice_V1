import { Link } from "react-router-dom";
import { CheckCircle2, Circle } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { useCompany } from "../auth/CompanyContext";
import { Card, PageHeader, Spinner } from "../components/ui";

export default function DashboardPage() {
  const { user } = useAuth();
  const { company } = useCompany();
  if (!company) return <Spinner />;

  const checklist = [
    { done: !!company.address, label: "Add the registered business address" },
    { done: !!company.pin_code, label: "Add the PIN code" },
    { done: !!company.phone, label: "Add a contact phone number" },
    { done: !!company.gstin && company.gstin_verified, label: "Verify the GSTIN against your GST registration" },
    { done: !!company.authorized_signatory, label: "Add the authorized signatory" },
    { done: !!company.logo, label: "Upload the company logo" },
  ];
  const remaining = checklist.filter((c) => !c.done).length;
  const isAdmin = user.role === "admin";

  return (
    <>
      <PageHeader
        title={`Welcome${user.full_name ? `, ${user.full_name}` : ""}`}
        subtitle={company.name}
      />
      <div className="space-y-6">
        <Card
          title="Company setup"
          description={remaining ? `${remaining} item(s) to finish before issuing official invoices.` : "Your company profile is complete."}
        >
          <ul className="space-y-2">
            {checklist.map((c) => (
              <li key={c.label} className="flex items-center gap-2 text-sm">
                {c.done ? <CheckCircle2 size={18} className="text-green-600" /> : <Circle size={18} className="text-slate-300" />}
                <span className={c.done ? "text-slate-500" : ""}>{c.label}</span>
              </li>
            ))}
          </ul>
          {remaining > 0 && isAdmin && (
            <Link to="/settings/company" className="inline-block mt-4 text-sm font-medium text-brand-600 hover:underline">
              Go to company settings →
            </Link>
          )}
          {remaining > 0 && !isAdmin && (
            <p className="mt-4 text-sm text-slate-500">Ask an administrator to complete these in company settings.</p>
          )}
        </Card>
        <Card title="Sales and receivables">
          <p className="text-sm text-slate-500">
            Invoice, payment and GST figures will appear here once invoicing is added. Nothing is shown until real records exist.
          </p>
        </Card>
      </div>
    </>
  );
}
