import { AlertTriangle } from "lucide-react";

interface ReasoningListProps {
  items: string[];
}

export function ReasoningList({ items }: ReasoningListProps) {
  if (items.length === 0) return <p className="text-sm text-muted-foreground">No findings</p>;

  return (
    <ul className="space-y-2">
      {items.map((item, i) => (
        <li key={i} className="flex items-start gap-2 text-sm">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
          <span>{item}</span>
        </li>
      ))}
    </ul>
  );
}
