import type { CurrentRun } from "@/types/run";
import ExcludeRunButton from "@/components/ExcludeRunButton";
import { formatNumber, formatPace, formatSpeed, formatTotalTime } from "@/lib/runFormatters";

type Props = {
  run: CurrentRun;
};

export default function IndividualRun({ run }: Props) {
  const workoutMetrics = [
    { label: "Total Time", value: formatTotalTime(run.totalTimeSeconds), unit: "h:mm:ss", color: "text-foreground" },
    { label: "Average Pace", value: formatPace(run.pace), unit: "min/mi", color: "text-foreground" },
    { label: "Average Speed", value: formatSpeed(run.pace), unit: "mph", color: "text-foreground" },
    { label: "Average Heart Rate", value: formatNumber(run.heartRate), unit: "bpm", color: "text-foreground" },
    { label: "Total Calories", value: formatNumber(run.totalCalories), unit: "kcal", color: "text-foreground" },
    { label: "Average Cadence", value: formatNumber(run.averageCadenceSpm), unit: "steps/min", color: "text-foreground" },
  ];

  return (
    <article
      aria-label={`Run summary for ${run.date}`}
      tabIndex={0}
      className="h-full overflow-y-auto overscroll-contain bg-background p-5 text-foreground focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-brand"
    >
      <div className="space-y-5">
        <div className="flex justify-end"><ExcludeRunButton run={run} /></div>
        <header className="flex flex-wrap items-start justify-between gap-4 rounded-2xl border border-border bg-surface-muted p-5 text-foreground">
          <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 text-sm text-foreground">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.75"
              strokeLinecap="round" strokeLinejoin="round" aria-hidden="true" className="h-5 w-5">
              <circle cx="15" cy="4" r="2" />
              <path d="m12 8 3 4 5 1 M4 11l5-3 3 1-2 6 4 3v4 M10 15l-4 5H2" />
            </svg>
            {run.isIndoor === true ? "Indoor Run" : run.isIndoor === false ? "Outdoor Run" : "Run Summary"}
          </div>
          <p className="mt-2 text-sm text-muted">
            <time dateTime={run.date}>{run.date.slice(2)}</time>
          </p>
          </div>
          <dl className="shrink-0 text-right">
            <dt className="text-xs font-medium uppercase tracking-widest text-muted">Total Distance</dt>
            <dd className="mt-1 flex flex-wrap items-baseline justify-end gap-2">
              <span className="text-5xl font-semibold tracking-tight text-foreground tabular-nums">
                {formatNumber(run.distanceMiles, 2)}
              </span>
              <span className="text-sm text-muted">miles</span>
            </dd>
          </dl>
        </header>

        <section aria-label="Workout details">
          <h3 className="mb-3 text-base font-semibold">Workout Details</h3>
          <dl className="grid grid-cols-2 gap-3">
            {workoutMetrics.map((metric) => (
              <div key={metric.label} className="min-w-0 rounded-xl border border-border bg-surface p-4 text-foreground">
                <dt className="text-xs leading-5 text-muted">{metric.label}</dt>
                <dd className="mt-2">
                  <span className={`block break-words text-2xl font-semibold tabular-nums ${metric.color}`}>
                    {metric.value}
                  </span>
                  <span className="mt-1 block text-xs text-muted">{metric.unit}</span>
                </dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-label="Heart rate details" className="rounded-xl border border-border bg-surface p-4">
          <h3 className="text-base font-semibold text-foreground">Heart Rate</h3>
          <p className="mt-2 text-3xl font-semibold text-foreground tabular-nums">
            {formatNumber(run.heartRate)} <span className="text-sm font-normal">bpm average</span>
          </p>
        </section>

        <section aria-label="Run conditions" className="rounded-xl border border-border bg-surface p-4">
          <h3 className="text-base font-semibold">Conditions &amp; Elevation</h3>
          <dl className="mt-3 divide-y divide-border text-sm">
            <div className="flex items-baseline justify-between gap-3 py-2">
              <dt className="text-muted">Temperature</dt>
              <dd className="font-semibold tabular-nums">{formatNumber(run.temperature, 1)} °F</dd>
            </div>
            <div className="flex items-baseline justify-between gap-3 py-2">
              <dt className="text-muted">Elevation</dt>
              <dd className="font-semibold tabular-nums">{formatNumber(run.elevationFeet)} ft</dd>
            </div>
          </dl>
        </section>
      </div>
    </article>
  );
}
