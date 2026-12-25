import {test} from "node:test";
import assert from "node:assert/strict";
import {requestSpeech} from "./speech.js";

test("requests audio and surfaces failure",async()=>{
  const blob=await requestSpeech("Hi","en",async(url,init)=>{
    assert.equal(url,"/api/speech");
    assert.deepEqual(JSON.parse(init.body),{text:"Hi",language:"en"});
    return {ok:true,blob:async()=>"WAV"};
  });
  assert.equal(blob,"WAV");
  await assert.rejects(requestSpeech("Hi","ne",async()=>({ok:false})),/Could not generate/);
});
