// TEST ONLY. Transaction-shaped in-memory double. Never shipped to docs/.
// Models asynchronous requests, atomic commits and add conflicts. Does not test
// native browser quota, disk durability, transaction scheduling or origin rules.
(()=>{const dbs=new Map();const clone=x=>structuredClone(x);const req=fn=>{const r={};queueMicrotask(()=>{try{r.result=fn();r.onsuccess?.()}catch(e){r.error=e;r.onerror?.()}});return r};
class DB{constructor(){this.stores=new Map();this.objectStoreNames={contains:n=>this.stores.has(n)}}createObjectStore(n){this.stores.set(n,new Map())}close(){}transaction(names,mode){return new Tx(this,Array.isArray(names)?names:[names],mode)}}
class Tx{constructor(db,names,mode){this.db=db;this.names=names;this.mode=mode;this.maps=new Map(names.map(n=>[n,new Map([...db.stores.get(n)].map(([k,v])=>[k,clone(v)]))]));this.pending=0;this.closed=false;this.timer=setTimeout(()=>this.commit(),0)}
 commit(){if(this.closed||this.pending)return;this.closed=true;if(this.mode==='readwrite')for(const [n,m] of this.maps)this.db.stores.set(n,m);this.oncomplete?.()}
 abort(){if(this.closed)throw Error('Transaction inactive');this.closed=true;clearTimeout(this.timer);queueMicrotask(()=>this.onabort?.())}
 op(fn){if(this.closed)throw Error('Transaction inactive');clearTimeout(this.timer);this.pending++;const r={};queueMicrotask(()=>{if(this.closed)return;try{r.result=fn();r.onsuccess?.()}catch(e){r.error=e;this.error=e;r.onerror?.();this.abort();return}finally{this.pending--}this.timer=setTimeout(()=>this.commit(),0)});return r}
 objectStore(n){const m=this.maps.get(n);return{getAll:()=>this.op(()=>[...m.values()].map(clone)),get:k=>this.op(()=>m.has(k)?clone(m.get(k)):undefined),put:r=>this.op(()=>m.set(r.key,clone(r))),add:r=>this.op(()=>{if(m.has(r.key))throw Error('ConstraintError');m.set(r.key,clone(r))}),delete:k=>this.op(()=>m.delete(k))}}
}
Object.defineProperty(globalThis,'indexedDB',{configurable:true,value:{open(name,version=1){const r={};queueMicrotask(()=>{let db=dbs.get(name);if(!db){db=new DB();dbs.set(name,db);r.result=db;db.version=version;r.onupgradeneeded?.()}else if(version>db.version){r.result=db;db.version=version;r.onupgradeneeded?.()}r.result=db;r.onsuccess?.()});return r}}});})();
