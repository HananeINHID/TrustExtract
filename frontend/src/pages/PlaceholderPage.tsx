export function PlaceholderPage({ title, owner }: { title: string; owner: string }) {
  return (
    <section className="space-y-3">
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="text-slateish">
        Route scaffold only. This screen is not implemented yet. Owner: {owner}.
      </p>
    </section>
  );
}
