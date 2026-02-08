import { useState, useEffect, useRef } from "react";
import { Input } from "@/components/ui/input";
import { Button } from "@/components/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Pencil, Save, X } from "lucide-react";
import type { PersonDetail, PersonVerifyRequest } from "@/types";

const RELATIONSHIP_TYPES = [
  "Family",
  "Friend",
  "Colleague",
  "Professional",
  "Acquaintance",
] as const;

interface PersonInfoFormProps {
  person: PersonDetail;
  onSave: (data: PersonVerifyRequest) => void;
  isSaving: boolean;
  isSaveError?: boolean;
}

interface FormState {
  name: string;
  email: string;
  company: string;
  title: string;
  phone: string;
  location: string;
  notes: string;
  relationshipType: string;
}

function personToFormState(person: PersonDetail): FormState {
  return {
    name: person.name || "",
    email: person.email || "",
    company: person.company || "",
    title: person.title || "",
    phone: person.phone || "",
    location: person.location || "",
    notes: person.notes || "",
    relationshipType: person.relationshipType || "",
  };
}

interface FieldRowProps {
  label: string;
  value: string | null;
  editing: boolean;
  inputValue: string;
  onChange: (value: string) => void;
  type?: string;
}

function FieldRow({
  label,
  value,
  editing,
  inputValue,
  onChange,
  type = "text",
}: FieldRowProps) {
  return (
    <div className="space-y-1">
      <label className="text-xs font-medium text-muted-foreground">
        {label}
      </label>
      {editing ? (
        <Input
          type={type}
          value={inputValue}
          onChange={(e) => onChange(e.target.value)}
          className="h-8 text-sm"
        />
      ) : (
        <p className="text-sm min-h-[32px] flex items-center">
          {value || (
            <span className="text-muted-foreground italic">Not set</span>
          )}
        </p>
      )}
    </div>
  );
}

export function PersonInfoForm({
  person,
  onSave,
  isSaving,
  isSaveError,
}: PersonInfoFormProps) {
  const [editing, setEditing] = useState(false);
  const [form, setForm] = useState<FormState>(() => personToFormState(person));
  const wasSavingRef = useRef(false);

  // Sync form state when person prop changes (e.g. after successful verify)
  useEffect(() => {
    if (!editing) {
      setForm(personToFormState(person));
    }
  }, [person, editing]);

  // Exit edit mode only after mutation completes successfully
  useEffect(() => {
    if (wasSavingRef.current && !isSaving && !isSaveError) {
      setEditing(false);
    }
    wasSavingRef.current = isSaving;
  }, [isSaving, isSaveError]);

  function handleCancel() {
    setForm(personToFormState(person));
    setEditing(false);
  }

  function handleSave() {
    const data: PersonVerifyRequest = {
      name: form.name || null,
      email: form.email || null,
      company: form.company || null,
      title: form.title || null,
      phone: form.phone || null,
      location: form.location || null,
      notes: form.notes || null,
      relationshipType: form.relationshipType || null,
    };
    onSave(data);
  }

  function updateField(field: keyof FormState) {
    return (value: string) =>
      setForm((prev) => ({ ...prev, [field]: value }));
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h3 className="text-sm font-semibold">Details</h3>
        {!editing && (
          <Button
            variant="ghost"
            size="sm"
            className="h-7 gap-1.5 text-xs"
            onClick={() => setEditing(true)}
          >
            <Pencil className="w-3 h-3" />
            Edit
          </Button>
        )}
      </div>

      <div className="grid gap-3">
        <FieldRow
          label="Name"
          value={person.name}
          editing={editing}
          inputValue={form.name}
          onChange={updateField("name")}
        />
        <FieldRow
          label="Email"
          value={person.email}
          editing={editing}
          inputValue={form.email}
          onChange={updateField("email")}
          type="email"
        />
        <FieldRow
          label="Company"
          value={person.company}
          editing={editing}
          inputValue={form.company}
          onChange={updateField("company")}
        />
        <FieldRow
          label="Title"
          value={person.title}
          editing={editing}
          inputValue={form.title}
          onChange={updateField("title")}
        />
        <FieldRow
          label="Phone"
          value={person.phone}
          editing={editing}
          inputValue={form.phone}
          onChange={updateField("phone")}
          type="tel"
        />
        <FieldRow
          label="Location"
          value={person.location}
          editing={editing}
          inputValue={form.location}
          onChange={updateField("location")}
        />

        {/* Relationship Type */}
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">
            Relationship
          </label>
          {editing ? (
            <Select
              value={form.relationshipType}
              onValueChange={updateField("relationshipType")}
            >
              <SelectTrigger className="h-8 text-sm">
                <SelectValue placeholder="Select type" />
              </SelectTrigger>
              <SelectContent>
                {RELATIONSHIP_TYPES.map((type) => (
                  <SelectItem key={type} value={type.toLowerCase()}>
                    {type}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          ) : (
            <p className="text-sm min-h-[32px] flex items-center capitalize">
              {person.relationshipType || (
                <span className="text-muted-foreground italic">Not set</span>
              )}
            </p>
          )}
        </div>

        {/* Notes */}
        <div className="space-y-1">
          <label className="text-xs font-medium text-muted-foreground">
            Notes
          </label>
          {editing ? (
            <textarea
              value={form.notes}
              onChange={(e) => updateField("notes")(e.target.value)}
              rows={3}
              className="flex w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background placeholder:text-muted-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 resize-none"
            />
          ) : (
            <p className="text-sm min-h-[32px]">
              {person.notes || (
                <span className="text-muted-foreground italic">No notes</span>
              )}
            </p>
          )}
        </div>
      </div>

      {editing && (
        <div className="flex items-center gap-2 pt-2">
          <Button
            size="sm"
            className="gap-1.5"
            onClick={handleSave}
            disabled={isSaving}
          >
            <Save className="w-3 h-3" />
            {isSaving ? "Saving..." : "Save"}
          </Button>
          <Button
            variant="ghost"
            size="sm"
            className="gap-1.5"
            onClick={handleCancel}
            disabled={isSaving}
          >
            <X className="w-3 h-3" />
            Cancel
          </Button>
        </div>
      )}
    </div>
  );
}
