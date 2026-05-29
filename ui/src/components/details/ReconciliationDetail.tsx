import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreGauge } from "@/components/shared/ScoreGauge";
import type { ReconciliationResult } from "@/types/reconciliation";

interface ReconciliationDetailProps {
  result: unknown;
}

export default function ReconciliationDetail({ result }: ReconciliationDetailProps) {
  const data = result as ReconciliationResult;
  const riskScore = data.score;

  return (
    <div className="space-y-6">
      {/* Score */}
      <div className="flex items-center gap-6 rounded-xl border border-indigo-400/20 bg-gradient-to-r from-indigo-500/[0.06] to-transparent p-4">
        <ScoreGauge score={riskScore} size={80} />
        <div>
          <h2 className="text-xl font-semibold text-indigo-400">Reconcilliation</h2>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-sm text-muted-foreground">Risk Score: {riskScore.toFixed(2)}</span>
          </div>
        </div>
      </div>
      <Card>
        <CardHeader><CardTitle className="text-base">Reconciliation Summary</CardTitle></CardHeader>
        <CardContent className="text-sm text-muted-foreground">
          {data.reasoning}
        </CardContent>
      </Card>
    </div>
  );
}
