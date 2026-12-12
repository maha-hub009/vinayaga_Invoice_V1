import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import api from "../api";
import { errorMessage } from "../utils/errors";

// Server-side search, filters, sorting and pagination for list pages.
export default function usePagedList(endpoint, initial = {}) {
  const [params, setParams] = useState({ page: 1, ordering: "name", ...initial });
  const [search, setSearch] = useState("");
  const [debounced, setDebounced] = useState("");
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const requestId = useRef(0);

  useEffect(() => {
    const t = setTimeout(() => setDebounced(search.trim()), 300);
    return () => clearTimeout(t);
  }, [search]);

  useEffect(() => {
    setParams((p) => (p.page === 1 ? p : { ...p, page: 1 }));
  }, [debounced]);

  const query = useMemo(() => ({ ...params, search: debounced || undefined }), [params, debounced]);

  const load = useCallback(async () => {
    const id = ++requestId.current;
    setLoading(true);
    setError(null);
    try {
      const { data } = await api.get(endpoint, { params: query });
      if (id === requestId.current) setData(data);
    } catch (err) {
      if (id === requestId.current) setError(errorMessage(err));
    } finally {
      if (id === requestId.current) setLoading(false);
    }
  }, [endpoint, query]);

  useEffect(() => {
    load();
  }, [load]);

  const setFilter = (key, value) => setParams((p) => ({ ...p, [key]: value, page: 1 }));
  const setPage = (page) => setParams((p) => ({ ...p, page }));
  const toggleSort = (field) =>
    setParams((p) => ({ ...p, ordering: p.ordering === field ? `-${field}` : field, page: 1 }));

  return { data, loading, error, params, query, search, setSearch, setFilter, setPage, toggleSort, reload: load };
}
