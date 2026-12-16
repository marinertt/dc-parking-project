/* Metres, disjoint sections, exact category membership, fixed resident denominators. */
(function(root){'use strict';
const BLOCKED=48;
function popcount(value){let n=0;while(value){value&=value-1;n++}return n}
function eligible(mask,selection,excludeBlocked){return !!(mask&selection)&&!(excludeBlocked&&(mask&BLOCKED))}
function metric(){return {length:0,multiple:0,blocked:0,categories:[0,0,0,0,0,0]}}
function add(result,length,mask,selection,sign=1){const m=length*sign;result.length+=m;if(popcount(mask&selection)>1)result.multiple+=m;if((mask&selection&15)&&(mask&BLOCKED))result.blocked+=m;for(let i=0;i<6;i++)if(mask&selection&(1<<i))result.categories[i]+=m}
function allocate(totals,section,selection,sign=1){add(totals.city,section[1],section[2],selection,sign);for(const [kind,allocations]of Object.entries(section[4]))for(const [index,length]of allocations)add(totals.regions[kind][index],length,section[2],selection,sign)}
function baseline(sections,counts,selection,excludeBlocked=false){const result={city:metric(),regions:{}};for(const [kind,count]of Object.entries(counts))result.regions[kind]=Array.from({length:count},metric);for(const section of sections)if(eligible(section[2],selection,excludeBlocked))allocate(result,section,selection);return result}
function copyMetric(m){return {...m,categories:[...m.categories]}}
function scenario(before,sections,removed,selection,excludeBlocked=false){const result={city:copyMetric(before.city),regions:{}};for(const [kind,rows]of Object.entries(before.regions))result.regions[kind]=rows.map(copyMetric);for(const id of new Set(removed)){const s=sections[id];if(!s||s[0]!==id)continue;if(eligible(s[2],selection,excludeBlocked))allocate(result,s,selection,-1)}return result}
function rate(length,population){return population>0?length*1000/population:null}
const api={popcount,eligible,baseline,scenario,rate};if(typeof module==='object'&&module.exports)module.exports=api;else root.RuleExplorerMath=api;
})(typeof globalThis!=='undefined'?globalThis:this);
