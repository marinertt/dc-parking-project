/* Length-based scenarios: fixed population, disjoint selectable curb sections. */
(function(root){'use strict';
function metrics(baseline,removed,population){const remaining=Math.max(0,baseline-Math.min(baseline,Math.max(0,removed)));return {baseline,removed:baseline-remaining,remaining,baselineRate:population>0?1000*baseline/population:null,rate:population>0?1000*remaining/population:null,baselineResidentsPer100m:baseline>0?100*population/baseline:null,residentsPer100m:remaining>0?100*population/remaining:null};}
function totals(sections,ids){const result=new Map();for(const id of ids){const s=sections[id];if(!s||s[0]!==id)continue;const key=s[1]+'|'+s[2];result.set(key,(result.get(key)||0)+s[3]);}return result;}
function removedFor(totals,cluster,evidence){let n=0;for(const [key,value] of totals){const [c,e]=key.split('|');if(c===cluster&&(evidence==='all'||e===evidence))n+=value;}return n;}
const api={metrics,totals,removedFor};if(typeof module==='object'&&module.exports)module.exports=api;else root.ParkingScenario=api;
})(typeof globalThis!=='undefined'?globalThis:this);
