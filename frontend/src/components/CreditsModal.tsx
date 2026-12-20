import { useEffect, useRef, useState } from "react";
import { X } from "lucide-react";
import { fetchCredits } from "../api";
import type { CreditsResponse } from "../types";

interface Props {
  open: boolean;
  onClose: () => void;
}

export function CreditsModal({ open, onClose }: Props) {
  const dialogRef = useRef<HTMLDialogElement | null>(null);
  const [credits, setCredits] = useState<CreditsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) {
      return;
    }
    if (open) {
      if (!dialog.open) {
        dialog.showModal();
      }
      if (!credits) {
        fetchCredits()
          .then(setCredits)
          .catch((err: unknown) =>
            setError(err instanceof Error ? err.message : "Failed to load credits"),
          );
      }
    } else if (dialog.open) {
      dialog.close();
    }
  }, [open, credits]);

  return (
    <dialog
      ref={dialogRef}
      className="credits-dialog"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === dialogRef.current) {
          onClose();
        }
      }}
    >
      <div className="dialog-inner">
        <div className="panel-header" style={{ marginBottom: 0 }}>
          <h2 className="panel-title">Open-Source Credits &amp; Clean-Room Notice</h2>
          <button type="button" className="btn btn-sm" onClick={onClose} aria-label="Close credits">
            <X size={14} /> Close
          </button>
        </div>

        {error && <div className="banner banner-error">{error}</div>}

        {credits && (
          <>
            <div className="banner banner-info">{credits.clean_room_notice}</div>
            <div className="table-wrap">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Library / Source</th>
                    <th>License</th>
                    <th>Role</th>
                  </tr>
                </thead>
                <tbody>
                  {credits.libraries.map((lib) => (
                    <tr key={lib.name}>
                      <td>
                        <strong>{lib.name}</strong>
                      </td>
                      <td className="mono">{lib.license}</td>
                      <td>{lib.role}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>
    </dialog>
  );
}
