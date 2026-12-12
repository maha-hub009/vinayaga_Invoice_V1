import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import api from "../api";

const CompanyContext = createContext(null);

export function CompanyProvider({ children }) {
  const [company, setCompany] = useState(null);

  const reload = useCallback(async () => {
    try {
      const { data } = await api.get("/company/profile/");
      setCompany(data);
    } catch {
      setCompany(null);
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  const value = useMemo(() => ({ company, setCompany, reload }), [company, reload]);
  return <CompanyContext.Provider value={value}>{children}</CompanyContext.Provider>;
}

export function useCompany() {
  return useContext(CompanyContext);
}
