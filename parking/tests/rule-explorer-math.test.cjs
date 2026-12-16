const assert=require('node:assert/strict'),m=require('../web/rule-explorer-math.js');
const counts={ward:2,smd:2};
const sections=[[0,10,3,[],{ward:[[0,6],[1,4]],smd:[[0,10]]},[]],[1,5,17,[],{ward:[[0,5]],smd:[[0,5]]},[]],[2,7,8,[],{ward:[[1,7]],smd:[[1,7]]},[]]];
const selected=m.baseline(sections,counts,15);assert.equal(selected.city.length,22);assert.equal(selected.city.multiple,10);assert.equal(selected.city.blocked,5);assert.equal(selected.city.categories[0],15);assert.equal(selected.city.categories[1],10);
assert.equal(m.baseline(sections,counts,1).city.length,15);assert.equal(m.baseline(sections,counts,2).city.length,10);assert.equal(m.baseline(sections,counts,3).city.length,15);assert.equal(m.baseline(sections,counts,15,true).city.length,17);
const after=m.scenario(selected,sections,[0,0],15);assert.equal(after.city.length,12);assert.equal(after.regions.ward[0].length,5);assert.equal(after.regions.ward[1].length,7);assert.equal(selected.city.length,22,'baseline immutable');assert.equal(m.rate(12,100),120);assert.equal(m.rate(0,100),0);assert.equal(m.rate(10,0),null);
for(let mask=0;mask<64;mask++){const b=m.baseline(sections,counts,mask);assert.equal(m.scenario(b,sections,[0,1,2],mask).city.length,0);assert.equal(b.regions.ward.reduce((n,a)=>n+a.length,0),b.city.length)}
assert.equal(m.baseline(sections,counts,0).city.length,0);console.log('Passed disjoint union, all 64 category combinations, blocked overlap, cross-boundary removals, duplicate clicks, fixed population ratios and baseline immutability.');
