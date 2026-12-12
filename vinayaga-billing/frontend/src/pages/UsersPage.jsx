import { useCallback, useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { UserPlus } from "lucide-react";
import api from "../api";
import { useAuth } from "../auth/AuthContext";
import { Alert, Button, Card, ConfirmDialog, Field, Input, PageHeader, Select, Spinner } from "../components/ui";
import { applyFieldErrors, errorMessage } from "../utils/errors";

function AddUserForm({ onCreated, onCancel }) {
  const { register, handleSubmit, setError, formState: { errors, isSubmitting } } = useForm({ defaultValues: { role: "billing" } });
  const [error, setErr] = useState(null);

  const onSubmit = async (values) => {
    setErr(null);
    try {
      await api.post("/users/", values);
      onCreated();
    } catch (err) {
      if (!applyFieldErrors(err, setError)) setErr(errorMessage(err));
    }
  };

  return (
    <Card title="Add user">
      <form onSubmit={handleSubmit(onSubmit)} noValidate className="grid gap-4 sm:grid-cols-2">
        {error && <div className="sm:col-span-2"><Alert>{error}</Alert></div>}
        <Field label="Email" htmlFor="u_email" error={errors.email} required>
          <Input id="u_email" type="email" {...register("email", { required: "Enter an email." })} />
        </Field>
        <Field label="Full name" htmlFor="u_name" error={errors.full_name}>
          <Input id="u_name" {...register("full_name")} />
        </Field>
        <Field label="Role" htmlFor="u_role" error={errors.role}>
          <Select id="u_role" {...register("role")}>
            <option value="billing">Billing Staff</option>
            <option value="admin">Administrator</option>
          </Select>
        </Field>
        <Field label="Temporary password" htmlFor="u_pw" error={errors.password} required hint="At least 10 characters. Ask them to change it after signing in.">
          <Input id="u_pw" type="password" autoComplete="new-password"
            {...register("password", { required: "Enter a password.", minLength: { value: 10, message: "Use at least 10 characters." } })} />
        </Field>
        <div className="sm:col-span-2 flex gap-2">
          <Button type="submit" loading={isSubmitting}>Create user</Button>
          <Button type="button" variant="secondary" onClick={onCancel}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}

export default function UsersPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState(null);
  const [error, setError] = useState(null);
  const [adding, setAdding] = useState(false);
  const [confirm, setConfirm] = useState(null); // user being deactivated
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const { data } = await api.get("/users/");
      setUsers(data);
    } catch (err) {
      setError(errorMessage(err));
    }
  }, []);
  useEffect(() => { load(); }, [load]);

  const patch = async (u, body) => {
    setError(null);
    setBusy(true);
    try {
      await api.patch(`/users/${u.id}/`, body);
      await load();
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
      setConfirm(null);
    }
  };

  return (
    <>
      <PageHeader
        title="Users"
        subtitle="People who can sign in to this company's billing account."
        actions={!adding && <Button onClick={() => setAdding(true)}><UserPlus size={16} /> Add user</Button>}
      />
      <div className="space-y-6">
        {error && <Alert>{error}</Alert>}
        {adding && <AddUserForm onCreated={() => { setAdding(false); load(); }} onCancel={() => setAdding(false)} />}
        <Card>
          {!users ? <Spinner /> : (
            <div className="overflow-x-auto -m-5">
              <table className="w-full text-sm">
                <thead className="text-left text-slate-500 border-b border-slate-100">
                  <tr><th className="px-5 py-3 font-medium">User</th><th className="px-3 py-3 font-medium">Role</th><th className="px-3 py-3 font-medium">Status</th><th className="px-5 py-3" /></tr>
                </thead>
                <tbody>
                  {users.map((u) => {
                    const isMe = u.id === me.id;
                    return (
                      <tr key={u.id} className="border-b border-slate-50 last:border-0">
                        <td className="px-5 py-3">
                          <div className="font-medium">{u.full_name || u.email}</div>
                          {u.full_name && <div className="text-xs text-slate-500">{u.email}</div>}
                        </td>
                        <td className="px-3 py-3">
                          <Select aria-label={`Role for ${u.email}`} value={u.role} disabled={isMe || busy} className="!w-40"
                            onChange={(e) => patch(u, { role: e.target.value })}>
                            <option value="billing">Billing Staff</option>
                            <option value="admin">Administrator</option>
                          </Select>
                        </td>
                        <td className="px-3 py-3">
                          <span className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${u.is_active ? "bg-green-100 text-green-700" : "bg-slate-100 text-slate-600"}`}>
                            {u.is_active ? "Active" : "Inactive"}
                          </span>
                        </td>
                        <td className="px-5 py-3 text-right">
                          {isMe ? <span className="text-xs text-slate-400">You</span> : u.is_active ? (
                            <Button variant="secondary" onClick={() => setConfirm(u)}>Deactivate</Button>
                          ) : (
                            <Button variant="secondary" onClick={() => patch(u, { is_active: true })} disabled={busy}>Reactivate</Button>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
      <ConfirmDialog
        open={!!confirm}
        title="Deactivate user?"
        message={confirm ? `${confirm.email} will no longer be able to sign in. Their records are kept.` : ""}
        confirmLabel="Deactivate"
        loading={busy}
        onConfirm={() => patch(confirm, { is_active: false })}
        onCancel={() => setConfirm(null)}
      />
    </>
  );
}
