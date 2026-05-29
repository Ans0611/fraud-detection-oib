import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ScoreGauge } from "@/components/shared/ScoreGauge";
import { ReasoningList } from "@/components/shared/ReasoningList";
import { RiskBadge } from "@/components/shared/RiskBadge";
import type { LanguageToolResult } from "@/types/language";

interface LanguageDetailProps {
  result: unknown;
}

export default function LanguageDetail({ result }: LanguageDetailProps) {
  const data = result as LanguageToolResult;
  const language = data.language;
  const toolErrors = Object.entries(data.tool_errors ?? {});

  if (!language) {
    return (
      <Card>
        <CardHeader><CardTitle className="text-base">Language Analysis</CardTitle></CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <p>No language analysis output was returned.</p>
          {toolErrors.length > 0 && (
            <ul className="list-disc space-y-1 pl-5">
              {toolErrors.map(([tool, message]) => (
                <li key={tool}><span className="font-mono text-xs">{tool}</span>: {message}</li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    );
  }

  const riskScore = 1 - language.final_language_quality_score;
  const languageRisk = 1 - language.final_language_quality_score;
  const spellRisk = 1 - language.spell_score;
  const grammarRisk = 1 - language.grammar_score;
  const documentType = language.document_type || data.document_type || "unknown";
  const stats = [
    { label: "Language Risk", value: languageRisk.toFixed(2), color: "text-emerald-400", border: "border-l-emerald-400/40" },
    { label: "Spelling Risk", value: spellRisk.toFixed(2), color: "text-blue-400", border: "border-l-blue-400/40" },
    { label: "Grammar Risk", value: grammarRisk.toFixed(2), color: "text-amber-400", border: "border-l-amber-400/40" },
  ];

  return (
    <div className="space-y-6">
      {/* Score */}
      <div className="flex items-center gap-6 rounded-xl border border-rose-400/20 bg-gradient-to-r from-rose-500/[0.06] to-transparent p-4">
        <ScoreGauge score={riskScore} size={80} />
        <div>
          <h2 className="text-xl font-semibold text-rose-400">Language Analysis</h2>
          <div className="mt-1 flex items-center gap-2">
            <span className="text-sm text-muted-foreground">Risk Score: {riskScore.toFixed(2)}</span>
            <RiskBadge level={language.risk} />
          </div>
        </div>
      </div>

      {/* Summary stats */}
      <div className="grid grid-cols-3 gap-3">
        {stats.map((stat) => (
          <Card key={stat.label} className={`border-l-2 ${stat.border}`}>
            <CardContent className="p-3 text-center">
              <p className={`text-2xl font-bold ${stat.color}`}>{stat.value}</p>
              <p className="text-xs text-muted-foreground">{stat.label}</p>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader><CardTitle className="text-base">Risk Rationale</CardTitle></CardHeader>
        <CardContent className="space-y-2 text-sm text-muted-foreground">
          <div className="flex items-center justify-between">
            <span>Document Type</span>
            <span className="font-mono text-xs">{documentType}</span>
          </div>
          <p>{language.risk_reason}</p>
        </CardContent>
      </Card>

      {/* Reasoning */}
      <Card>
        <CardHeader><CardTitle className="text-base">Analysis Reasoning</CardTitle></CardHeader>
        <CardContent>
          <ReasoningList items={language.reasoning} />
        </CardContent>
      </Card>

      {toolErrors.length > 0 && (
        <Card>
          <CardHeader><CardTitle className="text-base">Tool Errors</CardTitle></CardHeader>
          <CardContent>
            <ul className="space-y-2 text-sm text-muted-foreground">
              {toolErrors.map(([tool, message]) => (
                <li key={tool}>
                  <span className="font-mono text-xs">{tool}</span>: {message}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
