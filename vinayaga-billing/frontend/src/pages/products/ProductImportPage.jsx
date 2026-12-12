import { useRef, useState } from "react";
import { Link } from "react-router-dom";
import { Download } from "lucide-react";
import api from "../../api";
import { Alert, Button, Card, PageHeader } from "../../components/ui";
import { downloadBlob } from "../../utils/format";
import { errorMessage } from "../../utils/errors";

export default function ProductImportPage() {
  const input = useRef(null);
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState(null); // {type, text, errors?}
  const [checked, setChecked] = useState(false);

  const downloadTemplate = async () => {
    try {
      const res = await api.get("/products/template/", { responseType: "blob" });
      downloadBlob(res.data, "products-template.csv");
    } catch (err) {
      setResult({ type: "error", text: errorMessage(err, "Could not download the template.") });
    }
  };

  const send = async (dryRun) => {
    if (!file) return;
    setBusy(true);
    setResult(null);
    try {
      const body = new FormData();
      body.append("file", file);
      const { data } = await api.post("/products/import/", body, { params: dryRun ? { dry_run: "true" } : {} });
      if (dryRun) {
        setChecked(true);
        setResult({ type: "success", text: `The file is valid: ${data.count} product(s) ready to import.` });
      } else {
        setResult({ type: "success", text: `Imported ${data.created} product(s).` });
        setFile(null);
        setChecked(false);
        if (input.current) input.current.value = "";
      }
    } catch (err) {
      setChecked(false);
      const d = err?.response?.data;
      setResult({ type: "error", text: errorMessage(err, "Import failed."), errors: d?.errors, count: d?.error_count });
    } finally {
      setBusy(false);
    }
  };

  return (
    <>
      <PageHeader title="Import products" subtitle="Add many products at once from an Excel (.xlsx) or CSV file." />
      <div className="space-y-6">
        <Card title="1. Get the template">
          <p className="text-sm text-slate-600 mb-3">
            Columns: <code>name</code>, <code>item_code</code>, <code>description</code>, <code>unit</code>,{" "}
            <code>selling_price</code>, <code>gst_rate</code>, <code>hsn_sac</code>, <code>status</code>.
            Required: name, selling_price and gst_rate (use 0 for none). Status is <code>active</code> or <code>inactive</code> (blank = active).
            Item codes must be unique, and the whole file is rejected if any row has an error.
          </p>
          <Button variant="secondary" onClick={downloadTemplate}><Download size={16} /> Download CSV template</Button>
        </Card>
        <Card title="2. Check and import">
          <div className="space-y-4">
            <div>
              <label htmlFor="csv" className="block text-sm font-medium mb-1">Excel (.xlsx) or CSV file (up to 2 MB)</label>
              <input
                ref={input}
                id="csv"
                type="file"
                accept=".csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                className="text-sm"
                onChange={(e) => { setFile(e.target.files?.[0] || null); setResult(null); setChecked(false); }}
              />
            </div>
            <div className="flex gap-2">
              <Button variant="secondary" disabled={!file} loading={busy} onClick={() => send(true)}>Check file</Button>
              <Button disabled={!file || !checked} loading={busy} onClick={() => send(false)}>Import</Button>
            </div>
            {result && (
              <Alert type={result.type}>
                {result.text}
                {result.errors?.length > 0 && (
                  <div className="mt-2 overflow-x-auto">
                    <p className="font-medium">{result.count} row(s) with errors{result.count > result.errors.length ? ` (showing ${result.errors.length})` : ""}:</p>
                    <ul className="list-disc pl-5 mt-1 space-y-0.5">
                      {result.errors.map((e, i) => <li key={i}>Row {e.row}: {e.message}</li>)}
                    </ul>
                  </div>
                )}
              </Alert>
            )}
            <Link to="/products" className="inline-block text-sm text-brand-600 hover:underline">← Back to products</Link>
          </div>
        </Card>
      </div>
    </>
  );
}