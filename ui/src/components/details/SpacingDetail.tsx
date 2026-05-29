import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { ScoreGauge } from "@/components/shared/ScoreGauge";
import { RiskBadge } from "@/components/shared/RiskBadge";
import type { RiskLevel } from "@/types/font";
import type { SpacingDetectionResult } from "@/types/spacing";

interface SpacingDetailProps {
  result: unknown;
}

function getRiskLevel(score: number): RiskLevel {
  if (score < 0.3) return "low";
  if (score < 0.6) return "medium";
  return "high";
}

export default function SpacingDetail({ result }: SpacingDetailProps) {
  const data = result as SpacingDetectionResult;
  const riskLevel = getRiskLevel(data.fraud_score);
  const signals = Object.entries(data.signals ?? {});

  return (
    <div className="space-y-6">
      <div className="flex items-center gap-6 rounded-xl border border-amber-400/20 bg-gradient-to-r from-amber-500/[0.06] to-transparent p-4">
        <ScoreGauge score={data.fraud_score} size={80} />
        <div>
          <h2 className="text-xl font-semibold text-amber-400">Spacing Detection</h2>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-sm text-muted-foreground">Score: {data.fraud_score.toFixed(2)}</span>
            <RiskBadge level={riskLevel} />
          </div>
        </div>
      </div>

      <Card>
        <CardHeader><CardTitle className="text-base">Summary</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          {data.summary}
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle className="text-base">Signals</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          {signals.length === 0 ? (
            <p className="text-sm text-muted-foreground">No spacing signals were returned.</p>
          ) : (
            signals.map(([key, signal]) => (
              <Card key={key} className="bg-muted/30">
                <CardContent className="space-y-2 p-4 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium">{key.replace(/_/g, " ")}</span>
                    <div className="flex items-center gap-2">
                      <Badge variant={signal.severity >= 2 ? "destructive" : "secondary"}>Severity {signal.severity}</Badge>
                      <Badge variant="outline">+{signal.score_contribution.toFixed(4)}</Badge>
                    </div>
                  </div>

                  <p className="text-muted-foreground">{signal.evidence}</p>
                  <p className="text-muted-foreground">{signal.reasoning}</p>

                  {signal.locations.length > 0 && (
                    <div className="text-xs text-muted-foreground">
                      Locations: {signal.locations.join(", ")}
                    </div>
                  )}

                  {signal.position_details.length > 0 && (
                    <div className="space-y-1 text-xs text-muted-foreground">
                      {signal.position_details.map((detail, index) => (
                        <div key={index}>
                          <span className="font-medium">{detail.where}</span>: expected {detail.expected}, observed {detail.observed}
                        </div>
                      ))}
                    </div>
                  )}
                </CardContent>
              </Card>
            ))
          )}
        </CardContent>
      </Card>
    </div>
  );
}
