import React, {useEffect,useRef,useState} from "react";
import {createRoot} from "react-dom/client";
import {DEFAULT_LANGUAGES,EXAMPLES,targetCodes,discoverLanguages,getStatus,requestTranslation} from "./api.js";
import "./styles.css";

const h=React.createElement;

function App(){
  const [text,setText]=useState("");
  const [selection,setSelection]=useState("all");
  const [languages,setLanguages]=useState(DEFAULT_LANGUAGES);
  const [connection,setConnection]=useState("checking");
  const [status,setStatus]=useState(null);
  const [outputs,setOutputs]=useState([]);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState("");
  const [copied,setCopied]=useState("");
  const abortRef=useRef(null);
  const statusAbort=useRef(null);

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
      const available=discoverLanguages(data);
      if(statusAbort.current!==ctrl)return;
      setStatus(data);setLanguages(available);setConnection("connected");
      setSelection(previous=>previous==="all" || Object.hasOwn(available,previous) ? previous : "all");
    }catch{
      if(statusAbort.current===ctrl)setConnection("offline");
    }finally{clearTimeout(timer)}
  }
  useEffect(()=>{refreshStatus();return()=>{abortRef.current?.abort();statusAbort.current?.abort()}},[]);

  function updateText(value){setText(value);setOutputs([]);setError("");setCopied("")}
  function updateSelection(value){setSelection(value);setOutputs([]);setError("");setCopied("")}

  async function translate(event){
    event.preventDefault();
    if(busy||!text.trim()||!targets.length)return;
    const ctrl=new AbortController();
    abortRef.current=ctrl;
    const timer=setTimeout(()=>ctrl.abort("timeout"),900000);
    setBusy(true);setError("");setOutputs([]);setCopied("");
    try{
      setOutputs(await requestTranslation(text,targets,fetch,ctrl.signal));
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
  const statusLabel=connection==="checking"?"Checking API":connection==="offline"?"API offline":status?.state==="ready"?"Model ready":status?.state==="loading"?"Loading model":status?.state==="error"?"Model error":"API connected";
  const statusClass=connection==="offline"||status?.state==="error"?"offline":connection==="connected"?"connected":"checking";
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
      h("div",{className:"examples","aria-label":"Sample sentences",role:"group"},EXAMPLES.map(sample=>h("button",{key:sample.label,type:"button",className:"button",disabled:busy,title:sample.text,onClick:()=>updateText(sample.text)},sample.label))),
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
          h("p",{className:value?"translation":"muted",lang:value?language.code:"en",dir:value?"auto":"ltr"},value||"Translating…")
        );
      })
    ),
    h("footer",{className:"muted"},"Machine translation. Have a fluent speaker review it.")
  );
}

createRoot(document.getElementById("root")).render(h(App));
