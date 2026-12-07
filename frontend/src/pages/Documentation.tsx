import { PageHeader } from '@/components/ui/PageHeader';

const SECTIONS: { id: string; title: string; body: React.ReactNode }[] = [
  {
    id: 'start', title: 'Getting started',
    body: (
      <>
        <p>Open <strong>New analysis</strong> or go straight to the <strong>Malaria detection</strong> workspace. Upload one cell image, or switch to <strong>Batch</strong> to queue up to 50. Each image is analysed on the server, stored privately under your account and saved to your history.</p>
        <p>Bone fracture and brain tumor modules are in development. Their pages show the planned outputs; uploads open when their models are evaluated and deployed.</p>
      </>
    ),
  },
  {
    id: 'malaria', title: 'Malaria detection inputs',
    body: (
      <>
        <p>The malaria research model classifies <strong>single segmented red blood cells</strong> from Giemsa-stained thin blood smears as <em>Parasitized</em> or <em>Uninfected</em>. It was developed on cell crops, not whole slides or fields of view. Uploading a whole field, a thick smear or another stain is outside what the model was built for, and its output will not be meaningful.</p>
        <p>Images are resized and normalised by the server exactly as during training. The settings are listed on the Model performance page.</p>
      </>
    ),
  },
  {
    id: 'results', title: 'Reading a result',
    body: (
      <>
        <p><strong>Model output</strong> is the label the model assigns. <strong>Model probability</strong> is the model's score for that label between 0 and 1. It is not the probability that the patient has malaria, and a high score can still be wrong.</p>
        <p>For two-class models, a <strong>decision threshold</strong> converts the probability into a label. The result page marks the threshold on the probability bar.</p>
        <p><strong>Grad-CAM</strong> colours the regions that most influenced the output. Use it to check whether the model attended to parasite structures rather than cell edges, staining artefacts or background. It does not prove the model is correct.</p>
      </>
    ),
  },
  {
    id: 'unable', title: '"Unable to assess" results',
    body: (
      <>
        <p>The model is allowed to refuse. You will see <strong>Unable to assess</strong>, with the reasons, when the image fails the input checks (wrong size, blur, unusual colours or compression), when it is unlike the images the model was validated on, or when the score falls in a narrow uncertain band around the decision threshold.</p>
        <p>Unable to assess is never a negative result. Upload a suitable image or follow the standard laboratory procedure.</p>
      </>
    ),
  },
  {
    id: 'review', title: 'Reviewing and reporting',
    body: (
      <>
        <p>After examining the image yourself, record <em>Agree</em>, <em>Disagree</em> or <em>Uncertain</em> with a comment. Reviews are included in PDF reports and the CSV export, so you can measure agreement between the model and reviewers over time.</p>
        <p>PDF reports include the image, Grad-CAM overlay, probabilities, preprocessing, your review, the model's published test metrics and its limitations.</p>
      </>
    ),
  },
  {
    id: 'assistant', title: 'The assistant',
    body: (
      <p>The assistant answers questions about results, methods and the platform. When opened from a result, it receives that analysis as text (label, probabilities, model version, review) but not the image. It explains; it does not diagnose or advise on treatment. Check anything important against primary sources.</p>
    ),
  },
  {
    id: 'status', title: 'Module status',
    body: (
      <ul className="list-disc space-y-1.5 pl-5">
        <li><strong>Live</strong>: the module accepts analyses when its model is deployed on the server.</li>
        <li><strong>Awaiting model deployment</strong>: the module is live but the server has no model loaded yet; uploads are disabled.</li>
        <li><strong>In development</strong>: the model is still being built and evaluated; uploads are disabled.</li>
      </ul>
    ),
  },
  {
    id: 'privacy', title: 'Data and privacy',
    body: (
      <>
        <p>Images are stored in a private bucket and served through links that expire after an hour. Only you can see your analyses. Every create, update, export, report download and delete is recorded in an audit log.</p>
        <p>Do not upload images that contain patient names, record numbers or other identifiers. Deleting an analysis removes its stored image and overlay.</p>
      </>
    ),
  },
  {
    id: 'limits', title: 'Limitations',
    body: (
      <ul className="list-disc space-y-1.5 pl-5">
        <li>MedVision is a research platform. No module is clinically validated or approved for diagnosis.</li>
        <li>The malaria dataset labels have not had independent expert microscopy review within this project.</li>
        <li>Patient-level splitting reduces one form of data leakage but does not show the model generalises to other hospitals, microscopes or staining protocols.</li>
        <li>The model does not estimate parasite density or species.</li>
      </ul>
    ),
  },
];

export function Documentation() {
  return (
    <div>
      <PageHeader title="Documentation" description="How to use MedVision AI and how to read what it tells you." />
      <div className="grid gap-10 lg:grid-cols-[200px_1fr]">
        <nav className="hidden lg:block" aria-label="On this page">
          <ul className="sticky top-20 space-y-1 text-sm">
            {SECTIONS.map((s) => <li key={s.id}><a href={`#${s.id}`} className="block rounded px-2 py-1 text-muted hover:bg-raised hover:text-ink">{s.title}</a></li>)}
          </ul>
        </nav>
        <article className="max-w-[68ch] space-y-10">
          {SECTIONS.map((s) => (
            <section key={s.id} id={s.id} className="scroll-mt-20">
              <h2 className="text-lg font-semibold">{s.title}</h2>
              <div className="mt-2.5 space-y-3 text-[15px] leading-7 text-ink/90">{s.body}</div>
            </section>
          ))}
        </article>
      </div>
    </div>
  );
}
