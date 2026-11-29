import AppleHealthImport from "@/components/AppleHealthImport";

const STEPS = [
  "On your iPhone, open the Health app.",
  "Tap your profile picture or initials in the top-right corner.",
  "Scroll to the bottom, tap Export All Health Data, then confirm.",
  "Wait for the export to finish. It can take several minutes and the file can be several GB.",
  "Send the file to your Mac: AirDrop it, or save it to iCloud Drive. You will get export.zip.",
  "Upload export.zip below. Use the zip rather than export.xml alone, because the zip includes your GPS routes.",
];

export default function ImportPage() {
  return (
    <div className="space-y-6">
      <header>
        <h1 className="w-fit border-b-2 border-divider pb-2 text-3xl font-bold tracking-tight text-brand md:text-4xl">
          Import
        </h1>
        <p className="mt-2 text-sm text-muted">
          The site shows demo data by default. Upload your own Apple Health export to see your running workouts
          here. Only this browser sees your import.
        </p>
      </header>

      <section aria-label="How to export from Apple Health" className="space-y-3">
        <h2 className="text-lg font-semibold">How to get your Apple Health export</h2>
        <ol className="list-decimal space-y-2 pl-5 text-sm">
          {STEPS.map((step) => (
            <li key={step}>{step}</li>
          ))}
        </ol>
        <p className="text-xs text-muted">
          Only running workouts are imported. Run this on your own computer, not on a hosted site, because the
          export contains your full health record.
        </p>
      </section>

      <AppleHealthImport />
    </div>
  );
}
