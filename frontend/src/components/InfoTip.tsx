import { useId, useRef, useState } from "react";
import { Info } from "lucide-react";

interface Props {
  label: string;
  text: string;
}

export function InfoTip({ label, text }: Props) {
  const [open, setOpen] = useState(false);
  const justFocusedRef = useRef(false);
  const tipId = useId();

  return (
    <span
      className="infotip-wrap"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button
        type="button"
        className="infotip-trigger"
        aria-label={label}
        aria-expanded={open}
        aria-describedby={open ? tipId : undefined}
        onFocus={() => {
          justFocusedRef.current = true;
          setOpen(true);
        }}
        onBlur={() => {
          justFocusedRef.current = false;
          setOpen(false);
        }}
        onClick={(e) => {
          e.stopPropagation();
          if (justFocusedRef.current) {
            justFocusedRef.current = false;
            setOpen(true);
            return;
          }
          setOpen((prev) => !prev);
        }}
      >
        <Info size={13} aria-hidden="true" />
      </button>
      {open && (
        <span id={tipId} role="tooltip" className="infotip-popover">
          {text}
        </span>
      )}
    </span>
  );
}
