import {test} from "node:test";
import assert from "node:assert/strict";
import {DEFAULT_LANGUAGES,targetCodes,discoverLanguages,getStatus,requestTranslation} from "./api.js";

test("all targets exclude English",()=>{
  assert.equal(targetCodes("all",DEFAULT_LANGUAGES).length,4);
  assert.deepEqual(targetCodes("mai_Deva",DEFAULT_LANGUAGES),["mai_Deva"]);
  assert.deepEqual(targetCodes("eng_Latn",DEFAULT_LANGUAGES),[]);
});
test("discovery excludes English from the target selector",()=>{
  const targets=discoverLanguages({target_languages:{...DEFAULT_LANGUAGES,eng_Latn:{name:"English"}}});
  assert.equal(Object.keys(targets).length,4);
  assert.ok(!Object.hasOwn(targets,"eng_Latn"));
});
test("status uses existing API",async()=>{
  assert.deepEqual(await getStatus(async url=>{assert.equal(url,"/api/status");return {ok:true,json:async()=>({state:"ready"})}}),{state:"ready"});
});
test("requests fixed English source and real model outputs",async()=>{
  const results=await requestTranslation(" Hi ",["mai_Deva"],"indictrans2",async(url,init)=>{
    assert.equal(url,"/api/translate");
    assert.equal(init.method,"POST");
    assert.deepEqual(JSON.parse(init.body),{source:"eng_Latn",model:"indictrans2",text:"Hi",targets:["mai_Deva"]});
    return {ok:true,json:async()=>({source:"eng_Latn",translations:[{target:"mai_Deva",text:"TEST_STUB"}]})};
  });
  assert.equal(results[0].text,"TEST_STUB");
});
test("surfaces model failure and missing target",async()=>{
  await assert.rejects(requestTranslation("Hi",["mai_Deva"],"nllb",async()=>({ok:false,status:503,json:async()=>({detail:"Model unavailable"})})),/Model unavailable/);
  await assert.rejects(requestTranslation("Hi",["mai_Deva"],"nllb",async()=>({ok:true,json:async()=>({translations:[]})})),/did not return/);
});
test("validates and batches all targets",async()=>{
  await assert.rejects(requestTranslation(" ",["npi_Deva"]),/Enter between/);
  await assert.rejects(requestTranslation("Hi",["eng_Latn"]),/not a target/);
  const batches=[];
  const codes=[...targetCodes("all",DEFAULT_LANGUAGES),"extra"];
  const results=await requestTranslation("Hi",codes,"nllb",async(_,init)=>{
    const {targets,source}=JSON.parse(init.body);assert.equal(source,"eng_Latn");batches.push(targets);
    return {ok:true,json:async()=>({source,translations:targets.map(target=>({target,text:"TEST_STUB"}))})};
  });
  assert.equal(batches.length,2);assert.equal(results.length,5);
});
