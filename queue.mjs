// Only the Klipe server can access this API. D1 never gets the vault key.
const ok = (data={}) => Response.json(data,{headers:{'Cache-Control':'no-store'}})
const conflict = () => new Response(null,{status:409})
export default {
 async fetch(request,env){
  if(request.method!=='POST'||!env.SERVICE||request.headers.get('Authorization')!=='Bearer '+env.SERVICE)
   return new Response(null,{status:403})
  const {op,owner,id,kind,counter,proof,platform,label,vault,rows,note,link,status}=await request.json()
  const sql=(q,...args)=>env.DB.prepare(q).bind(...args)
  const now=Date.now()
  if(op==='access-exists'){
   const found=await sql('SELECT 1 FROM access_keys WHERE owner=? LIMIT 1',owner).first()
   return ok({exists:!!found})
  }
  if(op==='access-add'){
   // Prevent a second registration using the same anonymous browser cookie.
   const r=await sql(`INSERT INTO access_keys(id,owner,kind,vault,counter)
    SELECT ?,?,?,?,? WHERE NOT EXISTS (SELECT 1 FROM access_keys WHERE owner=?)
    ON CONFLICT DO NOTHING`,id,owner,kind,vault,counter,owner).run()
   return ok({added:r.meta.changes===1})
  }
  if(op==='access-code'){
   // Only the authenticated server may give a signed-in user a new recovery code.
   const r=await sql(`INSERT INTO access_keys(id,owner,kind,vault,counter)
    VALUES(?,?,'code',?,0) ON CONFLICT(owner,kind) DO UPDATE SET id=excluded.id,vault=excluded.vault`,
    id,owner,vault).run()
   return ok({added:r.meta.changes===1})
  }
  if(op==='access-read'){
   const entry=await sql('SELECT vault,counter,owner FROM access_keys WHERE id=? AND kind=?',id,kind).first()
   return ok({entry})
  }
  if(op==='access-use'){
   const [used,update]=await env.DB.batch([
    sql('INSERT INTO access_proofs(id,expires) VALUES(?,?) ON CONFLICT DO NOTHING',proof,now+600000),
    sql("UPDATE access_keys SET counter=? WHERE id=? AND kind='passkey' AND (counter=0 OR counter<?)",counter,id,counter),
    sql('DELETE FROM access_proofs WHERE expires<?',now)
   ])
   return ok({valid:used.meta.changes===1 && update.meta.changes===1})
  }
  if(op==='list'){
   const [accounts,jobs]=await env.DB.batch([
    sql('SELECT id,platform,label FROM accounts WHERE owner=? ORDER BY platform,label',owner),
    sql("SELECT id,account,clip,due,status,note,link FROM jobs WHERE owner=? ORDER BY due DESC LIMIT 150",owner)
   ])
   return ok({accounts:accounts.results,jobs:jobs.results})
  }
  if(op==='connect'){
   const r=await sql(`INSERT INTO accounts(owner,id,platform,label,vault) SELECT ?,?,?,?,?
     WHERE (SELECT COUNT(*) FROM accounts WHERE owner=?)<20 OR EXISTS(SELECT 1 FROM accounts WHERE owner=? AND id=?)
     ON CONFLICT(owner,id) DO UPDATE SET vault=excluded.vault,label=excluded.label`,
     owner,id,platform,label,vault,owner,owner,id).run()
   return r.meta.changes?ok():conflict()
  }
  if(op==='unlink'){
   await env.DB.batch([
    sql("UPDATE jobs SET status='cancelled',payload=NULL,changed=? WHERE owner=? AND account=? AND status='scheduled'",now,owner,id),
    sql('DELETE FROM accounts WHERE owner=? AND id=?',owner,id)
   ])
   return ok()
  }
  if(op==='cancel'){
   const r=await sql("UPDATE jobs SET status='cancelled',payload=NULL,changed=? WHERE owner=? AND id=? AND status='scheduled'",now,owner,id).run()
   return r.meta.changes?ok():conflict()
  }
  if(op==='enqueue'){
   // An account check and the whole fan-out run in one transaction. A NULL
   // account aborts the batch. Replays with the same id do nothing.
   await env.DB.batch(rows.map(r=>sql(`INSERT INTO jobs(id,owner,account,clip,due,changed,status,payload)
     VALUES(?,?,(SELECT id FROM accounts WHERE owner=? AND id=? AND
     (SELECT count(*) FROM jobs WHERE owner=? AND status='scheduled')<100),?,?,?,'scheduled',?)
     ON CONFLICT(id) DO NOTHING`,r.id,owner,owner,r.account,owner,r.clip,r.due,now,r.payload)))
   await Promise.all(rows.map(async row=>{
    const timer=env.TIMER.get(env.TIMER.idFromName(row.id))
    const result=await timer.fetch('https://timer/',{method:'POST',body:JSON.stringify({id:row.id,due:row.due})})
    if(!result.ok)throw Error('Alarm')
   }))
   return ok()
  }
  if(op==='claim'){
   const [claim,job]=await env.DB.batch([
    sql("UPDATE jobs SET status='sending',changed=? WHERE id=? AND status='scheduled' AND due<=?",now,id,now),
    sql('SELECT j.owner,j.account,j.payload,a.vault FROM jobs j JOIN accounts a ON a.id=j.account AND a.owner=j.owner WHERE j.id=?',id)
   ])
   return ok({job:claim.meta.changes?job.results[0]||null:null})
  }
  if(op==='finish'){
   await sql("UPDATE jobs SET status=?,note=?,link=?,payload=NULL,changed=? WHERE id=? AND status='sending'",status,note,link,now,id).run()
   return ok()
  }
  return new Response(null,{status:400})
 }
}

// One durable SQLite alarm per delivery. The immutable deadline and the
// conditional D1 claim protect against retries and duplicate notifications.
export class Delivery {
 constructor(ctx,env){this.ctx=ctx;this.env=env}
 async fetch(request){
  const {id,due}=await request.json()
  await this.ctx.storage.put('id',id)
  await this.ctx.storage.setAlarm(Math.max(Date.now()+500,due))
  return ok()
 }
 async alarm(){
  const {storage}=this.ctx,env=this.env
  const id=await storage.get('id')
  if(!id)return
  const read=()=>env.DB.prepare('SELECT status,changed,due FROM jobs WHERE id=?').bind(id).first()
  let job=await read()
  if(job?.status==='scheduled' && job.due<=Date.now()){
   if(Date.now()>job.due+3600000){
    await env.DB.prepare("UPDATE jobs SET status='failed',note='Créneau dépassé',payload=NULL WHERE id=? AND status='scheduled'").bind(id).run()
   }else{
    let code="indisponible"
    try{
     const res=await fetch('https://klipe-studio.onrender.com/api/dispatch',{
      method:'POST',redirect:'manual',headers:{Authorization:'Bearer '+env.SERVICE,'Content-Type':'application/json'},
      body:JSON.stringify({id})})
     code=String(res.status)
     await res.text()
    }catch(error){code=error.name}
    await env.DB.prepare("UPDATE jobs SET note=? WHERE id=? AND status='scheduled'").bind("Nouvel essai automatique · serveur "+code,id).run()
   }
   job=await read()
  }
  if(job?.status==='scheduled')return storage.setAlarm(Math.max(job.due,Date.now()+60000))
  if(job?.status==='sending'){
   if(job.changed+300000>Date.now())return storage.setAlarm(job.changed+301000)
   await env.DB.prepare("UPDATE jobs SET status='unknown',payload=NULL WHERE status='sending' AND id=?").bind(id).run()
  }
  await env.DB.prepare("DELETE FROM jobs WHERE changed<? AND status NOT IN ('scheduled','sending')").bind(Date.now()-30*86400000).run()
  await storage.deleteAll()
 }
}
