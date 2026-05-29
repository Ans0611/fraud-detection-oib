import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ScoreGauge } from "@/components/shared/ScoreGauge";
import { ReasoningList } from "@/components/shared/ReasoningList";
import type { MetadataAnalysisResult } from "@/types/metadata";

interface MetadataDetailProps {
  result: unknown;
}

export default function MetadataDetail({ result }: MetadataDetailProps) {
  const data = result as MetadataAnalysisResult;
  const fields = data.metadata_fields;

  const fieldRows = [
    { label: "Author", value: fields.author },
    { label: "Creator", value: fields.creator },
    { label: "Producer", value: fields.producer },
    { label: "Creation Date", value: fields.creation_date },
    { label: "Modification Date", value: fields.mod_date },
  ];

  const reasoningPoints = data.reasoning
    .split(/\.\s+/)
    .filter(Boolean)
    .map((s) => (s.endsWith(".") ? s : `${s}.`));

  return (
    <div className="space-y-6">
      {/* Score */}
      <div className="flex items-center gap-6 rounded-xl border border-cyan-400/20 bg-gradient-to-r from-cyan-500/[0.06] to-transparent p-4">
        <ScoreGauge score={data.score} size={80} />
        <div>
          <h2 className="text-xl font-semibold text-cyan-400">Metadata Analysis</h2>
          <p className="text-sm text-muted-foreground">
            Score: {data.score.toFixed(2)} — {data.score < 0.3 ? "Low" : data.score < 0.6 ? "Medium" : data.score < 0.8 ? "High" : "Critical"} risk
          </p>
        </div>
      </div>

      {/* Metadata Fields */}
      <Card>
        <CardHeader><CardTitle className="text-base">Document Metadata</CardTitle></CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead className="w-40">Field</TableHead>
                <TableHead>Value</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {fieldRows.map((row) => (
                <TableRow key={row.label}>
                  <TableCell className="font-medium">{row.label}</TableCell>
                  <TableCell className="font-mono text-sm">{row.value ?? "—"}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </CardContent>
      </Card>

      {/* Revisions */}
      {fields.revisions.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Revision History</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead className="w-16">#</TableHead>
                  <TableHead>Creator</TableHead>
                  <TableHead>Producer</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Modified</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {fields.revisions.map((rev) => (
                  <TableRow key={rev.revision_number}>
                    <TableCell>{rev.revision_number}</TableCell>
                    <TableCell className="font-mono text-xs">{rev.creator ?? "—"}</TableCell>
                    <TableCell className="font-mono text-xs">{rev.producer ?? "—"}</TableCell>
                    <TableCell className="text-xs">{rev.creation_date ?? "—"}</TableCell>
                    <TableCell className="text-xs">{rev.mod_date ?? "—"}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Reasoning */}
      <Card>
        <CardHeader><CardTitle className="text-base">Analysis Reasoning</CardTitle></CardHeader>
        <CardContent>
          <ReasoningList items={reasoningPoints} />
        </CardContent>
      </Card>
    </div>
  );
}
