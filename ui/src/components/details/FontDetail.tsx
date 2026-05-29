import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { Badge } from "@/components/ui/badge";
import { ScoreGauge } from "@/components/shared/ScoreGauge";
import { ReasoningList } from "@/components/shared/ReasoningList";
import { RiskBadge } from "@/components/shared/RiskBadge";
import type { FontAnalysisResult } from "@/types/font";

interface FontDetailProps {
  result: unknown;
}

export default function FontDetail({ result }: FontDetailProps) {
  const data = result as FontAnalysisResult;

  return (
    <div className="space-y-6">
      {/* Score + Risk Level */}
      <div className="flex items-center gap-6 rounded-xl border border-violet-400/20 bg-gradient-to-r from-violet-500/[0.06] to-transparent p-4">
        <ScoreGauge score={data.score} size={80} />
        <div>
          <h2 className="text-xl font-semibold text-violet-400">Font Analysis</h2>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-sm text-muted-foreground">Score: {data.score.toFixed(2)}</span>
            <RiskBadge level={data.risk_level} />
          </div>
        </div>
      </div>

      {/* Reasoning */}
      <Card>
        <CardHeader><CardTitle className="text-base">Analysis Reasoning</CardTitle></CardHeader>
        <CardContent>
          <ReasoningList items={data.reasoning} />
        </CardContent>
      </Card>

      {/* Page Contributions */}
      {data.page_contributions.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Page Contributions</CardTitle></CardHeader>
          <CardContent className="space-y-4">
            {data.page_contributions.map((page) => (
              <Card key={page.page_number} className="bg-muted/30">
                <CardContent className="p-4">
                  <div className="mb-2 flex items-center justify-between">
                    <span className="text-sm font-medium">Page {page.page_number}</span>
                    <div className="flex items-center gap-2">
                      {page.page_type && (
                        <Badge variant="outline" className="text-xs">{page.page_type}</Badge>
                      )}
                      <Badge variant={page.score >= 0.5 ? "destructive" : "secondary"}>
                        {page.score.toFixed(2)}
                      </Badge>
                    </div>
                  </div>
                  {page.findings.length > 0 && (
                    <ul className="space-y-1">
                      {page.findings.map((f, i) => (
                        <li key={i} className="flex items-start gap-2 text-xs text-muted-foreground">
                          <Badge variant="outline" className="shrink-0 text-[10px]">{f.severity}</Badge>
                          <span>{f.message}</span>
                        </li>
                      ))}
                    </ul>
                  )}
                </CardContent>
              </Card>
            ))}
          </CardContent>
        </Card>
      )}

      {/* Document-level Findings */}
      {data.findings.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Document Findings</CardTitle></CardHeader>
          <CardContent>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Code</TableHead>
                  <TableHead>Message</TableHead>
                  <TableHead>Severity</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.findings.map((f, i) => (
                  <TableRow key={i}>
                    <TableCell className="font-mono text-xs">{f.code}</TableCell>
                    <TableCell className="text-sm">{f.message}</TableCell>
                    <TableCell><Badge variant="outline">{f.severity}</Badge></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}

      {/* Extraction Info */}
      <Card>
        <CardHeader><CardTitle className="text-base">Extraction Details</CardTitle></CardHeader>
        <CardContent>
          <div className="grid grid-cols-2 gap-2 text-sm">
            <span className="text-muted-foreground">Text Extractor</span>
            <span className="font-mono text-xs">{data.extraction.native_text_extractor}</span>
            <span className="text-muted-foreground">Raster Extractor</span>
            <span className="font-mono text-xs">{data.extraction.raster_extractor}</span>
            <span className="text-muted-foreground">Failure Policy</span>
            <span className="font-mono text-xs">{data.extraction.raster_failure_policy}</span>
            <span className="text-muted-foreground">Page Mode</span>
            <span className="font-mono text-xs">{data.extraction.page_mode_hint}</span>
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
