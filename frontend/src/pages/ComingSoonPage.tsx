export function ComingSoonPage({
  title,
  milestone,
  description,
}: {
  title: string;
  milestone: string;
  description: string;
}) {
  return (
    <div className="max-w-3xl mx-auto bg-card border border-borderSubtle rounded-2xl p-8 text-center space-y-3 shadow-sm">
      <span className="inline-block px-2.5 py-1 rounded-full text-xs font-medium bg-seafoam/25 text-deepOcean border border-seafoam">
        {milestone}
      </span>
      <h1 className="text-xl font-semibold text-ink">{title}</h1>
      <p className="text-sm text-mutedInk">{description}</p>
    </div>
  );
}
