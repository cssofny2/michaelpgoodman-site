
(function(){
 var cfg=window.MUSE_GIFT||{};var slug=document.body.dataset.slug;
 document.querySelectorAll("[data-referral-code]").forEach(function(e){e.textContent=cfg.referralCode||""});
 document.querySelectorAll("[data-join-link]").forEach(function(e){e.href=cfg.joinUrl||"https://muse.ai/join"});
 document.querySelectorAll("[data-reward]").forEach(function(e){e.textContent=cfg.rewardLine||""});
 var v=(cfg.videos||{})[slug];var box=document.getElementById("videoBox");
 if(v&&box){box.innerHTML='<video controls playsinline poster="" src="'+v+'"></video>';}
 var copy=document.getElementById("copyCode");
 if(copy)copy.onclick=function(){navigator.clipboard&&navigator.clipboard.writeText(cfg.referralCode||"");copy.textContent="Copied ✓";};
 // Guided questions
 var answers={};var steps=[].slice.call(document.querySelectorAll(".qstep"));var cur=0;
 var bar=document.getElementById("bar");
 function show(i){steps.forEach(function(s,j){s.style.display=j===i?"block":"none"});if(bar)bar.style.width=(steps.length?((i)/steps.length*100):0)+"%";}
 steps.forEach(function(step,si){
   step.querySelectorAll(".qbtn").forEach(function(btn){
     btn.onclick=function(){
       var multi=step.dataset.multi==="1";
       if(multi){btn.classList.toggle("sel");}
       else{step.querySelectorAll(".qbtn").forEach(function(b){b.classList.remove("sel")});btn.classList.add("sel");}
       answers[step.dataset.q]=[].slice.call(step.querySelectorAll(".qbtn.sel")).map(function(b){return b.dataset.v});
       if(!multi){setTimeout(function(){cur++;if(cur<steps.length)show(cur);else finish();},250);}
     };
   });
   var next=step.querySelector(".nextbtn");
   if(next)next.onclick=function(){cur++;if(cur<steps.length)show(cur);else finish();};
 });
 var ideas={
  reminders:["Never forget: ask Muse to remind you about appointments, birthdays, bills and medicines — and to keep checking until it's done."],
  health:["Health helper: keep track of appointments, questions for your doctor, walks, sleep and how you feel, in plain words."],
  family:["Family helper: draft messages, plan get-togethers, remember birthdays and gift ideas, and share photos and news."],
  money:["Money helper: watch bills and subscriptions, compare prices before you buy, and find savings you may be missing."],
  work:["Work helper: write emails, plan your day, research anything in minutes, and turn big jobs into small steps."],
  home:["Home helper: shopping lists, meal ideas from what's in the fridge, repair how-tos, and finding local help."],
  fun:["Fun helper: trips, music, movies, hobbies, learning something new — Muse plans it with you."],
  paperwork:["Paperwork helper: explain letters and forms in simple words, fill in drafts, and keep copies organized."],
  shopping:["Shopping helper: compare prices, check reviews, and never overpay."],
  phone:["Phone helper: Muse explains any phone or computer problem step by step, patiently, as many times as you need."]
 };
 function finish(){
   if(bar)bar.style.width="100%";
   var picked=[];(answers.focus||[]).concat(answers.time||[],answers.easier||[]).forEach(function(k){(ideas[k]||[]).forEach(function(t){if(picked.indexOf(t)<0)picked.push(t)})});
   if(!picked.length)picked=[ideas.reminders[0],ideas.family[0],ideas.fun[0]];
   var comfort=(answers.comfort||[])[0];
   var note=comfort==="new"?"New to this? Perfect — Mike will sit with you and set it up your way, one simple step at a time.":
     comfort==="some"?"You already use your phone — you'll be surprised how much more it can do with Muse helping.":
     "You're comfortable with tech — Muse can go as deep as you want: research, writing, planning, building.";
   document.getElementById("ideas").innerHTML="<p class='big'><b>Here is what your Muse could do for you first:</b></p>"+
     picked.slice(0,5).map(function(t){return "<div class='idea'>⭐ "+t+"</div>"}).join("")+
     "<p>"+note+"</p><p>Just talk to it like a person. Say what you need. It remembers, it checks, and it follows through.</p>";
   document.getElementById("result").style.display="block";
   document.getElementById("result").scrollIntoView({behavior:"smooth"});
 }
 if(steps.length)show(0);
 var skip=document.getElementById("skipQ");
 if(skip)skip.onclick=function(e){e.preventDefault();finish();};
})();
