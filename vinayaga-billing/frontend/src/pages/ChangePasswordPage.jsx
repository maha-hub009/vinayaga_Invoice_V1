import { useState } from "react";
import { useForm } from "react-hook-form";
import api from "../api";
import { Alert, Button, Card, Field, Input, PageHeader } from "../components/ui";
import { applyFieldErrors, errorMessage } from "../utils/errors";

export default function ChangePasswordPage() {
  const [msg, setMsg] = useState(null);
  const {
    register, handleSubmit, setError, reset, getValues,
    formState: { errors, isSubmitting },
  } = useForm();

  const onSubmit = async ({ old_password, new_password }) => {
    setMsg(null);
    try {
      await api.post("/auth/password/change/", { old_password, new_password });
      reset();
      setMsg({ type: "success", text: "Password changed." });
    } catch (err) {
      if (!applyFieldErrors(err, setError)) setMsg({ type: "error", text: errorMessage(err) });
    }
  };

  return (
    <>
      <PageHeader title="Change password" />
      <div className="max-w-md">
        <Card>
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
            {msg && <Alert type={msg.type}>{msg.text}</Alert>}
            <Field label="Current password" htmlFor="old_password" error={errors.old_password} required>
              <Input id="old_password" type="password" autoComplete="current-password"
                {...register("old_password", { required: "Enter your current password." })} />
            </Field>
            <Field label="New password" htmlFor="new_password" error={errors.new_password} required
              hint="At least 10 characters. Avoid common or all-numeric passwords.">
              <Input id="new_password" type="password" autoComplete="new-password"
                {...register("new_password", { required: "Enter a new password.", minLength: { value: 10, message: "Use at least 10 characters." } })} />
            </Field>
            <Field label="Confirm new password" htmlFor="confirm" error={errors.confirm} required>
              <Input id="confirm" type="password" autoComplete="new-password"
                {...register("confirm", { validate: (v) => v === getValues("new_password") || "Passwords do not match." })} />
            </Field>
            <Button type="submit" loading={isSubmitting}>Change password</Button>
          </form>
        </Card>
      </div>
    </>
  );
}
