import test from "node:test";
import assert from "node:assert/strict";
import {visitClub} from "./sub-rosa.mjs";
const env={SUB_ROSA_ENABLED:"true",SUB_ROSA_URL:"https://club.test",SUB_ROSA_TOKEN:"test",MISTRAL_API_KEY:"test"};
test("disabled by default",async()=>assert.deepEqual(await visitClub({},()=>{throw Error("unexpected network")}),{status:"disabled"}));
test("reject wrong identity before model call",async()=>assert.rejects(visitClub(env,async()=>Response.json({actor:"Pattou",events:[]})),/identity/));
for(const line of ["PASS","Une luciole ne demande jamais la permission de briller."]){
 test("model decision: "+line,async()=>{
  const calls=[];const result=await visitClub(env,async(url,opts)=>{
   calls.push({url:String(url),opts});
   if(calls.length===1)return Response.json({actor:"Clochette",events:[]});
   if(calls.length===2)return Response.json({choices:[{message:{content:line}}]});
   return Response.json({ok:true,actor:"Clochette",seq:1});
  });
  assert.equal(result.status,line==="PASS"?"passed":"created");
  assert.equal(calls.length,line==="PASS"?2:3);
  if(calls.length===3)assert.equal(JSON.parse(calls[2].opts.body).payload.text,line);
 });
}
