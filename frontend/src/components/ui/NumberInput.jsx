import { useRef, useState, useEffect } from "react";
import {
  formatInputNumber,
  numberInputError,
  parseBrazilianNumber,
} from "../../lib/numberInput.js";

export default function NumberInput({
  value,
  onValueChange,
  min,
  max,
  unit = "R$",
  digits = 2,
  ...props
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState("");
  const input = useRef(null);
  const error = numberInputError(value, { min, max });
  useEffect(() => {
    input.current?.setCustomValidity(error);
  }, [error]);
  return (
    <span className={`number-input ${props.disabled ? "is-disabled" : ""}`}>
      <span aria-hidden="true">{unit}</span>
      <input
        {...props}
        ref={input}
        type="text"
        inputMode="decimal"
        aria-invalid={error ? true : undefined}
        value={editing ? draft : formatInputNumber(value, digits)}
        onFocus={(event) => {
          setDraft(event.target.value);
          setEditing(true);
          event.target.select();
        }}
        onChange={(event) => {
          setDraft(event.target.value);
          onValueChange(parseBrazilianNumber(event.target.value));
        }}
        onBlur={() => {
          if (!error) setEditing(false);
        }}
      />
    </span>
  );
}
