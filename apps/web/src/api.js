export const DEFAULT_LANGUAGES = {
  npi_Deva: { name: "Nepali", native: "नेपाली", code: "ne" },
  mai_Deva: { name: "Maithili", native: "मैथिली", code: "mai" },
  bho_Deva: { name: "Bhojpuri", native: "भोजपुरी", code: "bho" },
  awa_Deva: { name: "Awadhi", native: "अवधी", code: "awa" },
  mag_Deva: { name: "Magahi", native: "मगही", code: "mag" },
  sat_Beng: { name: "Santali (Bengali script)", native: "সাঁওতালি", code: "sat" },
};
export const EXAMPLES = [
  { label: "Greeting", text: "Good morning. How are you?" },
  { label: "Everyday", text: "I am going to school." },
  { label: "Official", text: "The meeting has been postponed until tomorrow." },
  { label: "Conditional", text: "I will not come if it rains." },
];

export function targetCodes(selection, languages) {
  if (selection === "all") return Object.keys(languages).filter(code=>code!=="eng_Latn");
  return selection !== "eng_Latn" && Object.hasOwn(languages, selection) ? [selection] : [];
}

export function discoverLanguages(status) {
  const available = status?.target_languages || status?.languages;
  if (!available || !Object.keys(available).length) throw new Error("The server did not publish its supported languages.");
  const targets=Object.fromEntries(Object.entries(available).filter(([code])=>code!=="eng_Latn"));
  if (!Object.keys(targets).length) throw new Error("No supported translation targets.");
  return targets;
}

async function readResponse(response) {
  let json;
  try { json = await response.json(); }
  catch { throw new Error("The translation server did not return JSON. Check its address and status."); }
  if (!response.ok) {
    const detail = json.detail;
    throw new Error(typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(d=>d.msg).join("; ") : `API returned HTTP ${response.status}.`);
  }
  return json;
}
export async function getStatus(fetcher=fetch,signal) {
  return readResponse(await fetcher("/api/status",{signal}));
}
export async function requestTranslation(text,targets,fetcher=fetch,signal) {
  const sentence=text.trim();
  if (!sentence || sentence.length>1000) throw new Error("Enter between 1 and 1,000 characters.");
  if (!targets.length) throw new Error("Select a target language.");
  if (targets.includes("eng_Latn")) throw new Error("English is the source, not a target.");
  const translations=[];
  // Keep requests in small batches to avoid a single oversized inference request.
  for(let i=0;i<targets.length;i+=4) {
    const batch=targets.slice(i,i+4);
    const data=await readResponse(await fetcher("/api/translate",{
      method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({source:"eng_Latn",text:sentence,targets:batch}),signal
    }));
    if(data.source && data.source!=="eng_Latn")throw new Error("The server returned an unexpected source language.");
    if(!Array.isArray(data.translations))throw new Error("The API returned an unexpected response.");
    for(const target of batch){
      const match=data.translations.find(item=>item.target===target && typeof item.text==="string" && item.text.trim());
      if(!match)throw new Error(`The API did not return a translation for ${target}.`);
      translations.push(match);
    }
  }
  return translations;
}
