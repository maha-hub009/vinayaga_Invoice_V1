import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { useForm } from "react-hook-form";
import { Receipt } from "lucide-react";
import { useAuth } from "../auth/AuthContext";
import { Alert, Button, Field, FullPageSpinner, Input } from "../components/ui";
import { errorMessage } from "../utils/errors";

export default function LoginPage() {
  const { user, loading, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [error, setError] = useState(null);
  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm();

  if (loading) return <FullPageSpinner />;
  const redirectTo = location.state?.from?.pathname || "/";
  if (user) return <Navigate to={redirectTo} replace />;

  const onSubmit = async ({ email, password }) => {
    setError(null);
    try {
      await login(email, password);
      navigate(redirectTo, { replace: true });
    } catch (err) {
      if (err?.response?.status === 429) setError("Too many attempts. Please wait a minute and try again.");
      else setError(errorMessage(err, "Could not sign in."));
    }
  };

  return (
    <main className="min-h-screen flex items-center justify-center p-4">
      <div className="w-full max-w-sm">
        <div className="text-center mb-6">
          <div className="mx-auto h-12 w-12 rounded-xl bg-brand-600 text-white flex items-center justify-center">
            <Receipt size={26} />
          </div>
          <h1 className="text-xl font-semibold mt-3">Vinayaga Engineering Works</h1>
          <p className="text-slate-500 text-sm">Sign in to Billing &amp; Invoices</p>
        </div>
        <form onSubmit={handleSubmit(onSubmit)} noValidate className="bg-white border border-slate-200 rounded-xl shadow-sm p-6 space-y-4">
          {error && <Alert>{error}</Alert>}
          <Field label="Email" htmlFor="email" error={errors.email}>
            <Input id="email" type="email" autoComplete="username" autoFocus
              {...register("email", { required: "Enter your email." })} />
          </Field>
          <Field label="Password" htmlFor="password" error={errors.password}>
            <Input id="password" type="password" autoComplete="current-password"
              {...register("password", { required: "Enter your password." })} />
          </Field>
          <Button type="submit" loading={isSubmitting} className="w-full">Sign in</Button>
        </form>
      </div>
    </main>
  );
}
