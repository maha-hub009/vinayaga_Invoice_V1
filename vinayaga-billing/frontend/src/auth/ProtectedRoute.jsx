import { Navigate, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";
import { FullPageSpinner } from "../components/ui";

export default function ProtectedRoute({ roles, children }) {
  const { user, loading } = useAuth();
  const location = useLocation();

  if (loading) return <FullPageSpinner />;
  if (!user) return <Navigate to="/login" replace state={{ from: location }} />;
  if (roles && !roles.includes(user.role)) {
    return (
      <div className="max-w-md mx-auto mt-16 text-center">
        <h1 className="text-lg font-semibold">Access denied</h1>
        <p className="text-slate-500 mt-1">You do not have permission to view this page.</p>
      </div>
    );
  }
  return children;
}
