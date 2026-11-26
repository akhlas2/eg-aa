interface PlaceholderPageProps {
  title: string;
  text: string;
  step: string;
}

export function PlaceholderPage({ title, text, step }: PlaceholderPageProps) {
  return (
    <>
      <h1>{title}</h1>
      <p>{text}</p>
      <p className="hint">Not built yet ({step}).</p>
    </>
  );
}
