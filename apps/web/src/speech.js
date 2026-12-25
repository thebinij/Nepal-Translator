export async function requestSpeech(text, language, fetcher = fetch, signal) {
  const response = await fetcher("/api/speech", {
    method: "POST", headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text, language }), signal,
  });
  if (!response.ok) throw new Error("Could not generate audio.");
  return response.blob();
}
