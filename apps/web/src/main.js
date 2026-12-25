import React, {useEffect,useRef,useState} from "react";
import {createRoot} from "react-dom/client";
import {DEFAULT_MODELS,EXAMPLES,targetCodes,discoverLanguages,getStatus,requestTranslation} from "./api.js";
import {requestSpeech} from "./speech.js";
import "./styles.css";

const h=React.createElement;
const icon=(...children)=>h("svg",{viewBox:"0 0 24 24",width:20,height:20,fill:"none",stroke:"currentColor",strokeWidth:2,strokeLinecap:"round",strokeLinejoin:"round","aria-hidden":"true"},...children);
const SPEAKER=icon(h("path",{d:"M11 5 6 9H2v6h4l5 4z"}),h("path",{d:"M15.5 8.5a5 5 0 0 1 0 7M19 5a10 10 0 0 1 0 14"}));
const STOP=icon(h("rect",{x:6,y:6,width:12,height:12,rx:2,fill:"currentColor"}));

function App(){
  const [text,setText]=useState("");
  const [selection,setSelection]=useState("all");
  const [models,setModels]=useState(DEFAULT_MODELS);
  const [modelKey,setModelKey]=useState("nllb");
  const [connection,setConnection]=useState("checking");
  const [outputs,setOutputs]=useState([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [copied,setCopied]=useState("");
  const [speechLanguages,setSpeechLanguages]=useState(["en","ne","mai","bho"]);
  const [playing,setPlaying]=useState("");
  const stopRef=useRef(()=>{});
  const abortRef=useRef(null);
  const statusAbort=useRef(null);

  const model=models[modelKey];
  const languages=model.target_languages;
  const options=Object.entries(languages);
  const targets=targetCodes(selection,languages);
  const resultMap=Object.fromEntries(outputs.map(out=>[out.target,out]));

  async function refreshStatus(){
    statusAbort.current?.abort();
    const ctrl=new AbortController();
    statusAbort.current=ctrl;
    const timer=setTimeout(()=>ctrl.abort(),12000);
    setConnection("checking");
    try{
      const data=await getStatus(fetch,ctrl.signal);
      if(!data.models)throw new Error("The server did not publish its models.");
      const available=Object.fromEntries(Object.entries(data.models).map(([key,m])=>[key,{...m,target_languages:discoverLanguages(m)}]));
      if(statusAbort.current!==ctrl)return;
      setModels(available);setSpeechLanguages(data.speech_languages||[]);setConnection("connected");
    }catch{
      if(statusAbort.current===ctrl)setConnection("offline");
    }finally{clearTimeout(timer)}
  }
  useEffect(()=>{refreshStatus();return()=>{abortRef.current?.abort();statusAbort.current?.abort()}},[]);

  useEffect(()=>()=>stopRef.current(),[]);

  function stopSpeech(){stopRef.current();stopRef.current=()=>{};setPlaying("")}
  async function speak(key,value,code){
    const wasPlaying=playing===key;
    stopSpeech();
    if(wasPlaying)return;
    setPlaying(key);
    let stopped=false;
    const ctrl=new AbortController(), audio=new Audio();
    stopRef.current=()=>{stopped=true;ctrl.abort();audio.pause();URL.revokeObjectURL(audio.src)};
    try{
      const blob=await requestSpeech(value,code,fetch,ctrl.signal);
      if(stopped)return;
      audio.src=URL.createObjectURL(blob);
      audio.onended=()=>{if(!stopped)setPlaying("")};
      await audio.play();
    }catch{if(!stopped){setPlaying("");setError("Could not play the voice.")}}
  }
  function speakButton(key,value,code,name){
    const active=playing===key;
    if(!speechLanguages.includes(code))return h("span",{className:"muted speak"},"Voice unavailable");
    return h("button",{type:"button",className:"button speak",disabled:!value.trim(),
      "aria-label":(active?"Stop ":"Listen to ")+name,title:active?"Stop":"Listen",
      onClick:()=>speak(key,value,code)},active?STOP:SPEAKER);
  }

  function updateText(value){stopSpeech();setText(value);setOutputs([]);setError("");setCopied("")}
  function updateSelection(value){stopSpeech();setSelection(value);setOutputs([]);setError("");setCopied("")}
  function updateModel(key){
    setModelKey(key);
    updateSelection(selection==="all"||Object.hasOwn(models[key].target_languages,selection)?selection:"all");
  }

  async function translate(event){
    event.preventDefault();
    if(busy||!text.trim()||!targets.length)return;
    const ctrl=new AbortController();
    abortRef.current=ctrl;
    const timer=setTimeout(()=>ctrl.abort("timeout"),900000);
    stopSpeech();setBusy(true);setError("");setOutputs([]);setCopied("");
    try{
      setOutputs(await requestTranslation(text,targets,modelKey,fetch,ctrl.signal));
      setConnection("connected");
    }catch(e){
      setError(ctrl.signal.aborted?"Stopped waiting for the response. The server may still be finishing inference.":e.message);
    }finally{
      clearTimeout(timer);
      if(abortRef.current===ctrl)abortRef.current=null;
      setBusy(false);
      refreshStatus();
    }
  }
  async function copyOutput(value,target){
    try{
      if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(value);
      else{
        const area=document.createElement("textarea");
        area.value=value;area.style.position="fixed";area.style.opacity="0";
        document.body.append(area);area.select();
        let ok=false;
        try{ok=document.execCommand("copy")}finally{area.remove()}
        if(!ok)throw Error();
      }
      setCopied(target);
    }catch{setError("Could not copy automatically. Select and copy the result manually.")}
  }
  const statusLabel=connection==="checking"?"Checking API":connection==="offline"?"API offline":model.state==="ready"?"Model ready":model.state==="loading"?"Loading model":model.state==="error"?"Model error":"API connected";
  const statusClass=connection==="offline"||model.state==="error"?"offline":connection==="connected"?"connected":"checking";
  return h("main",{className:"shell"},
    h("header",{className:"header"},
      h("h1",{className:"brand"},h("span",{className:"logo","aria-hidden":"true"},"अ"),"Nepal Translator"),
      h("div",{className:"connection"},
        h("span",{className:"status "+statusClass,role:"status"},h("i",{"aria-hidden":"true"}),statusLabel),
        connection==="offline"?h("button",{className:"button",type:"button",disabled:busy,onClick:refreshStatus},"Retry"):null
      )
    ),
    h("p",{className:"intro"},"Translate English into Nepal's regional languages."),
    h("form",{className:"translator",onSubmit:translate},
      h("div",{className:"model-row"},
        h("label",{htmlFor:"model"},"Model"),
        h("select",{id:"model",value:modelKey,disabled:busy,onChange:e=>updateModel(e.target.value)},
          Object.entries(models).map(([key,m])=>h("option",{key,value:key},m.name))
        ),
        h("p",{className:"license muted"},
          "License: ",h("a",{href:model.license_url,target:"_blank",rel:"noreferrer"},model.license),
          model.commercial_use?". Commercial use permitted, subject to the license terms.":". Non-commercial use only."
        )
      ),
      h("div",{className:"selection-row"},
        h("span",null,"English"),
        h("span",{"aria-hidden":"true"},"→"),
        h("label",{htmlFor:"target",className:"sr-only"},"Translate to"),
        h("select",{id:"target",value:selection,disabled:busy,onChange:e=>updateSelection(e.target.value)},
          h("option",{value:"all"},`All languages (${options.length})`),
          options.map(([code,l])=>h("option",{key:code,value:code},l.name))
        )
      ),
      h("label",{htmlFor:"source",className:"sr-only"},"English text"),
      h("textarea",{id:"source",value:text,maxLength:1000,disabled:busy,placeholder:"Enter English text",lang:"en",spellCheck:true,onChange:e=>updateText(e.target.value)}),
      h("div",{className:"examples","aria-label":"Sample sentences",role:"group"},EXAMPLES.map(sample=>h("button",{key:sample.label,type:"button",className:"button",disabled:busy,title:sample.text,onClick:()=>updateText(sample.text)},sample.label)),
        speakButton("source",text,"en","English text")),
      h("div",{className:"form-footer"},
        h("span",{className:"muted"},`${text.length} / 1,000`),
        h("div",{className:"actions"},
          busy?h("button",{className:"button",type:"button",onClick:()=>abortRef.current?.abort()},"Cancel")
            :h("button",{className:"button",type:"button",disabled:!text,onClick:()=>updateText("")},"Clear"),
          h("button",{className:"button primary",type:"submit",disabled:busy||!text.trim()||!targets.length},busy?"Translating…":"Translate")
        )
      )
    ),
    error?h("div",{className:"error",role:"alert"},h("span",null,error),h("button",{type:"button",className:"button","aria-label":"Dismiss error",onClick:()=>setError("")},"✕")):null,
    h("section",{className:"results","aria-live":"polite"},
      (busy||outputs.length?targets:[]).map(code=>{
        const language=languages[code], value=resultMap[code]?.text;
        return h("article",{className:"result",key:code},
          h("div",{className:"result-top"},
            h("h2",null,language.name,h("span",{className:"native",dir:"auto"},language.native)),
            value?h("button",{type:"button",className:"button",onClick:()=>copyOutput(value,code)},copied===code?"Copied":"Copy"):null
          ),
          h("p",{className:value?"translation":"muted",lang:value?language.code:"en",dir:value?"auto":"ltr"},value||"Translating…"),
          value?speakButton(code,value,language.code,language.name):null
        );
      })
    ),
    h("footer",{className:"muted"},"Machine translation. Have a fluent speaker review it.")
  );
}

createRoot(document.getElementById("root")).render(h(App));
