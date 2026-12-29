const $ = id => document.getElementById(id)
const app = $('app'), dialog = $('review')
let registration={},providers=[], safety, journal, editing, twin, home, circle, posts = [], tab = location.hash==='#inbox'?'Inbox':'Canvas', thread, messages, busy = false
const invite = new URLSearchParams(location.hash.slice(1)).get('invite')
let code = invite || ''
if (invite) history.replaceState(null,'',location.pathname)

let feedDays=0,feedScope="",feedPage=0,socialData, mode='personal', q='', folder='', pid=new URLSearchParams(location.hash.slice(1)).get('post')||''
let lang='en'
const words={
  Menu:['ಮೆನು','मेन्यू'],Explore:['ಅನ್ವೇಷಿಸಿ','खोजें'],Pocket:['ಪಾಕೆಟ್','पॉकेट'],Orbit:['ಆರ್ಬಿಟ್','ऑर्बिट'],Help:['ಸಹಾಯ','मदद'],
  Career:['ವೃತ್ತಿ','करियर'],Wellbeing:['ಯೋಗಕ್ಷೇಮ','कल्याण'],Studio:['ಸ್ಟುಡಿಯೋ','स्टूडियो'],
  "Newest posts first.":["ಇತ್ತೀಚಿನ ಪೋಸ್ಟ್‌ಗಳು ಮೊದಲು.", "सबसे नई पोस्ट पहले।"],
  "Ranked by pins, interests, friends and follows.":["ಪಿನ್‌ಗಳು, ಆಸಕ್ತಿಗಳು, ಸ್ನೇಹಿತರು ಮತ್ತು ನೀವು ಅನುಸರಿಸುವವರ ಆಧಾರದ ಮೇಲೆ.", "पिन, रुचियों, दोस्तों और फ़ॉलो के आधार पर क्रम।"],
  "Add a topic to find a collaborator.":["ಸಹಯೋಗಿಯನ್ನು ಹುಡುಕಲು ವಿಷಯ ಸೇರಿಸಿ.", "सहयोगी खोजने के लिए विषय जोड़ें।"],
  "Active":["ಸಕ್ರಿಯ", "सक्रिय"],
  "Paused":["ವಿರಾಮ", "रुका हुआ"],
  "Expired":["ಅವಧಿ ಮುಗಿದಿದೆ", "समय समाप्त"],
  "Set up discovery":["ಹುಡುಕಾಟ ಪ್ರಾರಂಭಿಸಿ", "खोज शुरू करें"],
  "Your Twin":["ನಿಮ್ಮ ಟ್ವಿನ್", "आपका ट्विन"],
  "Account recovery":["ಖಾತೆ ಮರುಪಡೆಯಿರಿ", "खाता बहाल करें"],
  "Use passkey":["ಪಾಸ್‌ಕೀ ಬಳಸಿ", "पासकी इस्तेमाल करें"],
  "Sign in instead":["ಲಾಗಿನ್ ಮಾಡಿ", "साइन इन करें"],
  "Remove member":["ಸದಸ್ಯರನ್ನು ತೆಗೆದುಹಾಕಿ", "सदस्य हटाएँ"],
  "Replace link":["ಲಿಂಕ್ ಬದಲಿಸಿ", "लिंक बदलें"],
  "View canvas":["ಕ್ಯಾನ್ವಾಸ್ ನೋಡಿ", "कैनवस देखें"],
  "Export memory":["ನೆನಪುಗಳನ್ನು ರಫ್ತು ಮಾಡಿ", "यादें निर्यात करें"],
  "Recent memory activity":["ಇತ್ತೀಚಿನ ಚಟುವಟಿಕೆಗಳು", "यादों की हाल की गतिविधि"],
  "Saved details":["ಉಳಿಸಿದ ವಿವರಗಳು", "सहेजे गए विवरण"],
  "Save preferences":["ಆದ್ಯತೆಗಳನ್ನು ಉಳಿಸಿ", "पसंद सहेजें"],
  "Writing preferences":["ಬರವಣಿಗೆಯ ಆದ್ಯತೆಗಳು", "लेखन की पसंद"],
  "Detail":["ವಿವರ", "विवरण"],
  "Category":["ವರ್ಗ", "श्रेणी"],
  "Save what matters. Choose exactly which details to share in each post.":["ಮುಖ್ಯವಾದುದನ್ನು ಉಳಿಸಿ. ಪ್ರತಿ ಪೋಸ್ಟ್‌ನಲ್ಲಿ ಹಂಚಿಕೊಳ್ಳುವ ವಿವರಗಳನ್ನು ಆಯ್ಕೆಮಾಡಿ.", "ज़रूरी बातें सहेजें। हर पोस्ट में साझा करने के लिए विवरण चुनें।"],
  "What should Twin remember?":["ಟ್ವಿನ್ ಏನನ್ನು ನೆನಪಿಡಬೇಕು?", "ट्विन क्या याद रखे?"],
  "Activity":["ಚಟುವಟಿಕೆ", "गतिविधि"],
  "Moderation decisions":["ನಿಯಂತ್ರಣ ನಿರ್ಧಾರಗಳು", "मॉडरेशन के फ़ैसले"],
  "Blocked accounts":["ನಿರ್ಬಂಧಿಸಿದ ಖಾತೆಗಳು", "ब्लॉक किए खाते"],
  "Your data":["ನಿಮ್ಮ ಮಾಹಿತಿ", "आपका डेटा"],
  "Devices":["ಸಾಧನಗಳು", "डिवाइस"],
  "Sign-in protection":["ಲಾಗಿನ್ ರಕ್ಷಣೆ", "साइन इन सुरक्षा"],
  "Safety & privacy":["ಸುರಕ್ಷತೆ ಮತ್ತು ಗೌಪ್ಯತೆ", "सुरक्षा और गोपनीयता"],
  "Send":["ಕಳುಹಿಸಿ", "भेजें"],
  "Introductions":["ಪರಿಚಯಗಳು", "परिचय"],
  "People to meet":["ಭೇಟಿಯಾಗಬಹುದಾದ ಜನರು", "इनसे मिलें"],
  "Explore related topics":["ಸಂಬಂಧಿತ ವಿಷಯಗಳನ್ನು ನೋಡಿ", "संबंधित विषय देखें"],
  "Match alerts":["ಹೊಂದಾಣಿಕೆಯ ಸೂಚನೆಗಳು", "मेल की सूचनाएँ"],
  "Save for 30 days":["30 ದಿನಗಳಿಗೆ ಉಳಿಸಿ", "30 दिनों के लिए सहेजें"],
  "All my circles, including future ones":["ಭವಿಷ್ಯದ ವಲಯಗಳೂ ಸೇರಿದಂತೆ ನನ್ನ ಎಲ್ಲಾ ವಲಯಗಳು", "मेरे सभी वर्तमान और भावी समूह"],
  "Look in":["ಹುಡುಕುವ ಸ್ಥಳ", "यहाँ खोजें"],
  "I can offer":["ನಾನು ನೀಡಬಹುದಾದ ಸಹಾಯ", "मैं मदद कर सकता हूँ"],
  "I’m looking for":["ನಾನು ಹುಡುಕುತ್ತಿರುವುದು", "मुझे चाहिए"],
  "Only you see these settings. Enter up to eight topics per field, separated by commas.":["ಈ ಸೆಟ್ಟಿಂಗ್‌ಗಳು ನಿಮಗೆ ಮಾತ್ರ ಕಾಣುತ್ತವೆ. ಪ್ರತಿ ಜಾಗದಲ್ಲಿ ಅಲ್ಪವಿರಾಮದಿಂದ ಬೇರ್ಪಡಿಸಿದ ಎಂಟು ವಿಷಯಗಳವರೆಗೆ ಬರೆಯಿರಿ.", "ये सेटिंग केवल आपको दिखती हैं। हर खाने में अल्पविराम से अलग करके आठ तक विषय लिखें।"],
  "Private topics":["ಖಾಸಗಿ ವಿಷಯಗಳು", "निजी विषय"],
  "Alerts":["ಸೂಚನೆಗಳು", "सूचनाएँ"],
  "Matches":["ಹೊಂದಾಣಿಕೆಗಳು", "मेल"],
  "See who can help and who could use your skills.":["ಪರಸ್ಪರ ಸಹಾಯ ಮಾಡಲು ಯಾರಿದ್ದಾರೆ ಎಂದು ನೋಡಿ.", "देखें कौन आपकी मदद कर सकता है और किसे आपके हुनर की ज़रूरत है।"],
  "Find a collaborator":["ಸಹಯೋಗಿಯನ್ನು ಹುಡುಕಿ", "सहयोगी खोजें"],
  "Preview for":["ಮುನ್ನೋಟ", "पूर्वावलोकन"],
  "Help me phrase it with Twin":["ಬರೆಯಲು ಟ್ವಿನ್ ಸಹಾಯ ಪಡೆಯಿರಿ", "लिखने में ट्विन की मदद लें"],
  "Message":["ಸಂದೇಶ", "संदेश"],
  "Topic":["ವಿಷಯ", "विषय"],
  "Update":["ಹೊಸ ಮಾಹಿತಿ", "अपडेट"],
  "Offer":["ನೆರವು", "पेशकश"],
  "Request":["ವಿನಂತಿ", "अनुरोध"],
  "Intent":["ಉದ್ದೇಶ", "उद्देश्य"],
  "Twin studio":["ಟ್ವಿನ್ ಸ್ಟುಡಿಯೋ", "ट्विन स्टूडियो"],
  "What could you help someone with today?":["ಇಂದು ನೀವು ಯಾರಿಗೆ ಸಹಾಯ ಮಾಡಬಹುದು?", "आज आप किसी की क्या मदद कर सकते हैं?"],
  "Start a circle":["ಹೊಸ ವಲಯ ಪ್ರಾರಂಭಿಸಿ", "नया समूह बनाएँ"],
  "Join a circle":["ವಲಯಕ್ಕೆ ಸೇರಿ", "समूह से जुड़ें"],
  "Invite link · Share privately":["ಆಹ್ವಾನ ಲಿಂಕ್ · ಖಾಸಗಿಯಾಗಿ ಹಂಚಿಕೊಳ್ಳಿ", "निमंत्रण लिंक · निजी तौर पर साझा करें"],
  "Everyone who joins can read the circle’s existing posts.":["ಸೇರುವ ಪ್ರತಿಯೊಬ್ಬರೂ ವಲಯದ ಹಿಂದಿನ ಪೋಸ್ಟ್‌ಗಳನ್ನು ಓದಬಹುದು.", "जुड़ने वाले सभी सदस्य समूह की पुरानी पोस्ट पढ़ सकते हैं।"],
  "Invite only":["ಆಹ್ವಾನ ಅಗತ್ಯ", "केवल निमंत्रण से"],
  "Create your account":["ನಿಮ್ಮ ಖಾತೆ ತೆರೆಯಿರಿ", "अपना खाता बनाएँ"],
  "Ask for a hand, share a skill, or start a project with someone in your circle.":["ಸಹಾಯ ಕೇಳಿ, ಕೌಶಲ್ಯ ಹಂಚಿಕೊಳ್ಳಿ ಅಥವಾ ನಿಮ್ಮ ವಲಯದವರೊಂದಿಗೆ ಯೋಜನೆ ಪ್ರಾರಂಭಿಸಿ.", "मदद माँगें, हुनर साझा करें या समूह में किसी के साथ काम शुरू करें।"],
  "Find your people.":["ನಿಮ್ಮ ಜನರನ್ನು ಹುಡುಕಿ.", "अपने लोगों को खोजें।"],
  Feed:['ಫೀಡ್','फ़ीड'],People:['ಜನರು','लोग'],Canvas:['ಕ್ಯಾನ್ವಾಸ್','कैनवस'],Twin:['ಟ್ವಿನ್','ट्विन'],
  Memory:['ನೆನಪು','यादें'],Circles:['ವಲಯಗಳು','समूह'],Inbox:['ಸಂದೇಶಗಳು','संदेश'],Safety:['ಸುರಕ್ಷತೆ','सुरक्षा'],
  Refresh:['ಮರುಲೋಡ್','रीफ़्रेश'],'Sign out':['ಹೊರಬನ್ನಿ','साइन आउट'],personal:['ನಿಮಗಾಗಿ','आपके लिए'],
  attending:['ನನ್ನ ಕಾರ್ಯಕ್ರಮಗಳು','मेरे कार्यक्रम'],following:['ಅನುಸರಿಸುತ್ತಿರುವವರು','फ़ॉलो किए गए'],latest:['ಇತ್ತೀಚಿನ','नवीनतम'],events:['ಕಾರ್ಯಕ್ರಮಗಳು','कार्यक्रम'],saved:['ಉಳಿಸಿದವು','सहेजे गए'],
  Search:['ಹುಡುಕಿ','खोजें'],Clear:['ತೆರವು','साफ़ करें'],Story:['ಕಥೆ','कहानी'],Event:['ಕಾರ್ಯಕ್ರಮ','कार्यक्रम'],
  Title:['ಶೀರ್ಷಿಕೆ','शीर्षक'],Details:['ವಿವರಗಳು','विवरण'],Publish:['ಪ್ರಕಟಿಸಿ','प्रकाशित करें'],Starts:['ಆರಂಭ','शुरुआत'],
  Circle:['ವಲಯ','समूह'],Profile:['ಪ್ರೊಫೈಲ್','प्रोफ़ाइल'],Name:['ಹೆಸರು','नाम'],Bio:['ಪರಿಚಯ','परिचय'],
  Follow:['ಅನುಸರಿಸಿ','फ़ॉलो करें'],Unfollow:['ಅನುಸರಣೆ ನಿಲ್ಲಿಸಿ','फ़ॉलो हटाएँ'],Accept:['ಒಪ್ಪಿಕೊಳ್ಳಿ','स्वीकार करें'],
  Decline:['ತಿರಸ್ಕರಿಸಿ','अस्वीकार करें'],Cancel:['ರದ್ದು','रद्द करें'],'Add friend':['ಸ್ನೇಹ ವಿನಂತಿ','दोस्त बनाएँ'],
  Unfriend:['ಸ್ನೇಹ ಕೊನೆಗೊಳಿಸಿ','दोस्ती हटाएँ'],Friends:['ಸ್ನೇಹಿತರು','दोस्त'],Block:['ನಿರ್ಬಂಧಿಸಿ','ब्लॉक करें'],
  Save:['ಉಳಿಸಿ','सहेजें'],Remove:['ತೆಗೆದುಹಾಕಿ','हटाएँ'],Report:['ವರದಿ ಮಾಡಿ','रिपोर्ट करें'],Delete:['ಅಳಿಸಿ','मिटाएँ'],
  Comments:['ಕಾಮೆಂಟ್‌ಗಳು','टिप्पणियाँ'],Comment:['ಕಾಮೆಂಟ್ ಮಾಡಿ','टिप्पणी करें'],Collection:['ಸಂಗ್ರಹ','संग्रह'],
  Thanks:['ಧನ್ಯವಾದ','धन्यवाद'],Celebrate:['ಸಂಭ್ರಮಿಸಿ','जश्न'],Support:['ಬೆಂಬಲ','समर्थन'],Going:['ಬರುತ್ತೇನೆ','आऊँगा'],
  'Cancel RSVP':['ಹಾಜರಾತಿ ರದ್ದು','नाम वापस लें'],'Copy link':['ಲಿಂಕ್ ನಕಲಿಸಿ','लिंक कॉपी करें'],
  'Link copied':['ಲಿಂಕ್ ನಕಲಾಗಿದೆ','लिंक कॉपी हुआ'],Expires:['ಕೊನೆ','समाप्ति'],Trending:['ಜನಪ್ರಿಯ','चर्चा में'],
  'No posts found':['ಪೋಸ್ಟ್‌ಗಳಿಲ್ಲ','कोई पोस्ट नहीं मिली'],'All collections':['ಎಲ್ಲಾ ಸಂಗ್ರಹಗಳು','सभी संग्रह'],
  'Your circles':['ನಿಮ್ಮ ವಲಯಗಳು','आपके समूह'],'Join circle':['ವಲಯ ಸೇರಿ','समूह में जुड़ें'],
  'Create circle':['ವಲಯ ರಚಿಸಿ','समूह बनाएँ'],'Create account':['ಖಾತೆ ತೆರೆಯಿರಿ','खाता बनाएँ'],
  'Sign in':['ಲಾಗಿನ್','साइन इन'],Handle:['ಬಳಕೆದಾರ ಹೆಸರು','यूज़रनेम'],Password:['ಗುಪ್ತಪದ','पासवर्ड'],
  'Welcome back':['ಮತ್ತೆ ಸ್ವಾಗತ','वापसी पर स्वागत है'],'Circle name':['ವಲಯದ ಹೆಸರು','समूह का नाम'],
  'Invite link or code':['ಆಹ್ವಾನ ಲಿಂಕ್ ಅಥವಾ ಕೋಡ್','निमंत्रण लिंक या कोड'],
  'Shared post':['ಹಂಚಿದ ಪೋಸ್ಟ್','साझा पोस्ट'],'End of feed':['ಫೀಡ್ ಮುಗಿದಿದೆ','फ़ीड समाप्त'],
  'Circle members only':['ವಲಯದ ಸದಸ್ಯರಿಗೆ ಮಾತ್ರ','केवल समूह सदस्यों के लिए']
}
const tr=k=>words[k]?.[{kn:0,hi:1}[lang]]||({personal:'For you',following:'Following',latest:'Latest',events:'Events',attending:'My events',reels:'Reels',stories:'Stories',reposts:'Reposts',saved:'Saved'}[k]||k)
const control=(action,label,id='',selected=false)=>button(action,tr(label),id,selected?'active':'')
const when=seconds=>new Date(seconds*1000).toLocaleString(lang,{dateStyle:'medium',timeStyle:'short'})
let batches=[],notePages=[],board,insights,screenIndex=0
function resetFeed(){
  batches=[];screenIndex=0
  feedPage=0
  feedDays=0
  pid=q=folder=feedScope=''
  if(location.hash.startsWith('#post='))history.replaceState(null,'',location.pathname)
}
function photoInput(){
  return home.photos?`<label>Photo · JPEG or PNG up to 2 MiB<input type="file" accept="image/jpeg,image/png" name="photo"></label>
    <label>Image description<input name="alt" maxlength="240"></label>`:''
}
function portraits(p,name){
  return ['cover','avatar'].map(slot=>p[slot]?`<img decoding="async" class="${slot}" src="/api/photos/profile/${esc(name)}/${slot}" alt="${esc(name)} · ${slot}" loading="lazy">`:'').join('')
}
async function upload(file){
  if(globalThis.twinPreview)twinPreview.requiresServer()
  if(file.size>2097152)throw Error('Choose an image up to 2 MiB.')
  const r=await fetch('/api/photos',{method:'POST',body:file,headers:{'X-Twin':'web','Content-Type':file.type}})
  if(!r.ok)throw Error('Photo unavailable. Check the format, storage and upload quota.')
  return (await r.json()).id
}
let directory,searchMembers='',memberPage=0
function explore(){
  const {listing:l,people,stats,more}=directory
  return `<div class="grid"><section><article><h1>Explore</h1>
    <p>Introductions shared with all signed-in members.</p>
    <form id="memberSearch" class="inline"><input aria-label="Find members" name="q" maxlength="80" value="${esc(searchMembers)}" placeholder="Skill, interest or handle"><button>Search</button></form></article>
    <article><h2>Member updates</h2>
    ${l?.listed&&!l.hidden?`<form id="publishNote"><label>New update<textarea required maxlength="500" name="body" placeholder="What are you making? Add a #topic"></textarea></label>
      <label><input type="checkbox" required name="publish"> Share this update with all signed-in members</label>
      <button>Publish update</button></form>`:'<p>Share your introduction to publish updates.</p>'}
    ${board.items.map(n=>`<section class="update"><small>@${esc(n.owner)} · ${when(n.created)} · ${esc(n.headline)}</small>
      <p class="body">${esc(n.body)}</p><div class="row">${esc(n.matched.join(' '))}
      ${n.owner===home.name?button('removeNote','Delete update',n.id):button('noteReport','Report update',n.id)+control('block','Block',n.owner)}</div></section>`).join('')||'<p>No matching updates in this batch.</p>'}
    <div class="row">${notePages.length?button('backNotes','Newer updates'):''}${board.cursor?button('olderNotes','Older updates'):''}</div></article>
    <h2>Introductions</h2>
    ${people.map(p=>`<article><small>@${esc(p.owner)}</small><h2>${esc(p.headline)}</h2>
      <p>${esc(p.bio)}</p><div class="row">${control('block','Block',p.owner)}
      ${button('directoryReport','Report introduction',p.owner)}</div></article>`).join('')||'<article>No matching introductions yet.</article>'}
    <div class="row">${memberPage?button('memberPage','Previous',memberPage-1):''}${more?button('memberPage','Next',memberPage+1):''}</div></section>
    <aside><article><h2>My introduction</h2>
    <p>Your handle, introduction and any updates you publish here are visible to signed-in members. Circle posts, photos and private profiles keep their original audiences.</p>
    ${l?.hidden?'<p>Hidden by moderation. Contact Support to appeal.</p>':''}
    <form id="directory"><label>Headline<input name="headline" required maxlength="60" value="${esc(l?.headline||'')}"></label>
    <label>What are you working on?<textarea name="bio" required maxlength="300">${esc(l?.bio||'')}</textarea></label>
    <label><input name="listed" type="checkbox" required> Show this introduction to all signed-in members</label>
    <button class="primary">Share introduction</button></form>
    ${l?.listed?button('unlist','Remove introduction'):''}</article>
    <article><h2>My last 30 days</h2><p>On your visible posts</p>
      <div class="stats">${Object.entries(stats).map(([k,n])=>`<div><b>${n}</b>${esc(k)}</div>`).join('')}</div>
    ${insights.length?`<h3>Top circle posts</h3><small>From your last 100 posts · excludes your own activity</small>
      ${insights.map(p=>`<div class="update">${button('viewStudio',p.topic,p.id)}<p>${p.reactions} reactions · ${p.comments} comments · ${p.reposts} reposts</p></div>`).join('')}`:''}
    </article></aside></div>`
}
function peopleView(){
  const {profile,people}=socialData
  return `<div class="grid"><div><article><h1>${tr('Profile')}</h1><small>${tr('Circle members only')}</small>
    ${portraits(profile,home.name)}<form id="profile">
    ${home.photos?['avatar','cover'].map(slot=>`<label>New ${slot}<input name="${slot}" type="file" accept="image/png,image/jpeg"></label>
      ${profile[slot]?`<label><input type="checkbox" name="remove_${slot}"> Remove ${slot}</label>`:''}`).join(''):''}<label>${tr('Name')}<input name="display" maxlength="48" required value="${esc(profile.display)}"></label>
    <label>Creator focus<input name="focus" maxlength="64" value="${esc(profile.focus||'')}" placeholder="Film, street photography…"></label>
    <label>Profile accent<select name="accent">${['Forest','Plum','Ocean'].map(a=>`<option ${a===profile.accent?'selected':''}>${a}</option>`).join('')}</select></label>
    <label>${tr('Bio')}<textarea name="bio" maxlength="240">${esc(profile.bio)}</textarea></label>
    <button class="primary">${tr('Save')}</button></form></article></div>
    <section><h2>${tr('People')} · ${people.length}</h2>${people.map(p=>{
      const state=p.relation
      return `<article class="creator ${esc(p.accent||'Forest')}">${portraits(p,p.name)}<h2>${esc(p.display)}</h2><small>@${esc(p.name)} ${state==='friends'?tr('Friends'):''}</small>
      <p><strong>${esc(p.focus||'')}</strong></p><p class="body">${esc(p.bio)}</p><div class="row">
      ${p.followed?control('unfollow','Unfollow',p.name,true):control('follow','Follow',p.name)}
      ${!state?control('request','Add friend',p.name):state==='incoming'?control('friend','Accept',p.name,true)+control('remove','Decline',p.name):control('remove',state==='sent'?'Cancel':'Unfriend',p.name)}
      ${control('block','Block',p.name)}</div></article>`
    }).join('')}</section></div>`
}
function momentForm(kind){
  return `<details><summary>＋ ${tr(kind)} ${kind==='Story'?'· 24 h':''}</summary>
  <form id="${kind}"><label>${tr('Circle')}<select name="cid">${home.circles.map(c=>`<option value="${c.id}" ${c.id===circle.id?'selected':''}>${esc(c.title)}</option>`).join('')}</select></label>
  <label>${tr('Title')}<input name="title" required maxlength="42"></label>
  <label>${tr('Details')}<textarea name="body" required maxlength="500"></textarea></label>
  ${photoInput()}${kind==='Event'?`<label>${tr('Starts')}<input type="datetime-local" name="starts" required></label>`:''}
  <button class="primary">${tr('Publish')}</button> <small>${tr('Circle members only')}</small></form></details>`
}
let workspace
// Compare only the selected visible output. The candidate never leaves the browser.
document.addEventListener('change',async event=>{
  const picker=event.target
  if(!picker.matches?.('.compare-output'))return
  const file=picker.files[0],result=picker.closest('details').querySelector('output')
  if(!file)return
  result.textContent='Comparing…'
  try{
    if(!file.size||file.size>3500000)throw Error('Choose a file up to 3.5 MB.')
    const response=await fetch(picker.dataset.url,{cache:'no-store'})
    if(!response.ok)throw Error('Output unavailable. Refresh to check access.')
    const reference=new Uint8Array(await response.arrayBuffer())
    const sample=new Uint8Array(await file.arrayBuffer())
    if(picker.files[0]!==file)return
    const same=sample.length===reference.length&&sample.every((v,i)=>v===reference[i])
    result.textContent=same?'Exact match · '+picker.dataset.origin:'No exact match. Origin unknown.'
  }catch(e){if(picker.files[0]===file)result.textContent=e.message}
})
function gallery(p,assets,source=false){
  if(!assets.length)return ''
  const group='gallery-'+p.id+(source?'-original':'')
  const lines=(p.brief||p.body).split('\n').filter(s=>s.trim())
  const alt=p.alt||assets[0].alt
  return `<div class="gallery" id="${group}" role="region" aria-label="${source?'Source':'Preview'} · ${esc(p.title||p.topic)}">
    <div class="slides">${assets.map((a,i)=>{
      const path='/api/studio/'+p.id+'/asset/'+a.slot
      const url=globalThis.twinPreview?.media[path]||path
      const description=esc(alt+' · '+lines[i%lines.length])
      return `<figure ${i?'hidden':''}>
      ${a.mime.startsWith('video/')?`<video controls playsinline preload="metadata" aria-label="${description}" src="${url}"></video>`:
      `<img decoding="async" loading="lazy" src="${url}" alt="${description}">`}
      <figcaption>${a.mime.startsWith('video/')?'Video · ':''}${esc(alt)}</figcaption>
      ${source?'':`<details><summary>Check a local copy</summary>
        <label>Compare with this output on your device
        <input class="compare-output" type="file" data-url="${url}" data-origin="${p.engine==='AI'?'AI-assisted Studio output':p.engine==='Edited'?'Edited Studio output':'Synthetic Studio output'}"></label>
        <output role="status"></output>
        <small>Only identical files match. This cannot determine the origin of a different or re-encoded file.</small></details>`}</figure>`
    }).join('')}</div>
    ${assets.length>1?`<div class="row">${button('previousSlide','← Previous',group)}<span aria-live="polite">1 / ${assets.length}</span>${button('nextSlide','Next →',group)}</div>`:''}
    <small>${source?'Submitted source':p.engine==='AI'?'AI-assisted · Synthetic media':p.engine==='Edited'?'Edited media':'Synthetic media'}</small>
    </div>`
}
function showProject(p){
  const own=p.owner===home.name
  const outputs=p.assets.filter(a=>a.slot>=0)
  const originals=p.assets.filter(a=>a.slot<0).reverse()
  const subject=p.subject===home.name
  return `<article class="project" id="project-${p.id}" tabindex="-1">
    <div class="row"><span class="tag">${esc(p.state)}</span><small>${esc(p.kind)} · ${esc(p.look)} · @${esc(p.owner)}</small></div>
    <h2>${esc(p.title)}</h2><p class="body">${esc(p.brief)}</p>
    <p>Audience · <b>${esc(p.audience)}</b></p>
    ${p.subject?`<p>Subject · @${esc(p.subject)} · ${p.approved?'Approved '+when(p.approved):'Awaiting permission'}</p>`:''}
    ${p.kind==='Reel'?`<small>${p.pace}s per scene · ${esc(p.motion)}${p.captions?' · Timed captions':''}</small>`:''}
    ${p.instruction?`<p>Model direction · ${esc(p.instruction)}</p>`:''}
    ${p.start_at?`<p>Trim from ${p.start_at}s</p>`:''}
    ${gallery(p,outputs)}
    ${originals.length?`<details ${p.state==='waiting'?'open':''}><summary>Source media</summary>${gallery(p,originals,true)}</details>`:''}
    ${p.state==='waiting'&&subject?`<p>Approve the source, brief and circle above for this project only. Withdraw at any time.</p>${button('releaseStudio','Verify and approve use',p.id,'primary')}`:''}
    ${own&&['draft','failed'].includes(p.state)?`<div class="row">${button('renderStudio','Render preview',p.id,'primary') +button('queueStudio','Queue render',p.id)}</div>`:''}
    ${p.state==='failed'?'<p>Render failed. Check the source, model and daily budget.</p>':''}
    ${['rendering','queued'].includes(p.state)?'<p>Refresh to check progress.</p>':''}
    ${p.state==='scheduled'?`<p>${p.story?'Story':'Post'} scheduled for ${when(p.due)}</p>
      ${own?`<details><summary>Change time</summary><form data-project="${p.id}" data-due="${p.due}">
      <label>New local time<input type="datetime-local" name="due" required></label>
      ${p.story?'<input type="hidden" name="story" value="1">':''}
      <label><input type="checkbox" name="approve" required> Confirm the new publication time</label>
      <button>Reschedule</button></form></details>${button('cancelStudio','Cancel schedule',p.id)}`:''}`:''}
    ${own&&p.state==='ready'?`<form id="review-${p.id}" data-project="${p.id}">
      <label>Schedule in local time, or leave empty to publish now<input type="datetime-local" name="due"></label>
      <label><input type="checkbox" name="story"> Publish as a 24-hour story · starts at publication</label>
      <label><input type="checkbox" name="approve" required> I reviewed the preview, description and audience.</label>
      <button class="primary">Confirm publication</button></form>`:''}
    <div class="row">${p.state==='published'?button('viewStudio','View post',p.id):''}
    ${button('withdrawStudio',subject?'Revoke and remove':'Delete project',p.id)}</div>
    </article>`
}
function studioView(){
  const {projects,ai,video,planner}=workspace
  const schedule=projects.filter(p=>p.owner===home.name&&p.state==='scheduled').sort((a,b)=>a.due-b.due)
  const zone=Intl.DateTimeFormat().resolvedOptions().timeZone
  return `<div class="hero studioHero"><small>Creative Studio</small><h1>Make a story.</h1>
    <p>Turn a short brief into a poster, a carousel or a silent vertical reel.</p></div>
    ${schedule.length?`<article class="agenda"><h2>Publishing calendar</h2><small>${esc(zone)} · next 30 days</small>
      ${schedule.map(p=>`<div><time>${when(p.due)}</time>${button('jumpStudio',p.title,p.id)}<small>${p.story?'24-hour story':esc(p.kind)} · ${esc(p.audience)}</small></div>`).join('')}</article>`:''}
    <div class="grid studioGrid"><article><h2>New project</h2>
    <form id="studioBrief">
      <fieldset class="formats"><legend>Format</legend>${['Poster','Carousel','Reel'].map((k,i)=>`<label><input type="radio" name="kind" value="${k}" ${i?'':'checked'}>${k}</label>`).join('')}</fieldset>
      <label>Circle<select name="circle">${home.circles.map(c=>`<option value="${c.id}" ${c.id===circle.id?'selected':''}>${esc(c.title)}</option>`).join('')}</select></label>
      <label>Title<input name="title" required maxlength="42" placeholder="Weekend sketch walk"></label>
      <label>Brief<textarea name="brief" required maxlength="804" placeholder="Meet at the lake&#10;Draw the skyline&#10;Share your sketches"></textarea></label>
      <small>One line for a poster. Use up to five lines of 160 characters for slides or scenes.</small>
      <div class="row">${button('planStudio','Build automatic reel','split')}
      ${planner?button('planStudio','Draft AI captions','ai'):''}</div>
      <small>Split your idea locally into editable scenes.${planner?' AI captions send only this text to the local language model.':''}</small>
      <div id="scenePlan" aria-live="polite"></div>
      <details><summary>Reel timing and motion</summary>
      <label>Seconds per scene<select name="pace"><option>2</option><option selected>3</option><option>4</option><option>5</option></select></label>
      <label>Still-image movement<select name="motion"><option>Still</option><option>Zoom</option><option>Drift</option></select></label>
      <label><input type="checkbox" name="captions"> Burn scene captions into a video clip</label>
      <small>Up to 15 seconds. Slides already include their captions. Clip captions follow your scene timing and the last one stays until the end.</small></details>
      <label>Accessible description<input name="alt" maxlength="400" required placeholder="Describe the visuals for someone who cannot see them"></label>
      <label>Palette and filter<select name="look"><option>Lagoon</option><option>Sunset</option><option>Indigo</option><option>Mono</option></select></label>
      <details><summary>Add or edit media</summary>
      <label>Up to five photos or one video · 2 MiB total<input name="source" type="file" multiple accept="image/jpeg,image/png,video/mp4,video/webm"></label>
      <small>Photos are cropped and enhanced. Video is cropped vertically, filtered and muted. Only the first 15 seconds after the trim point are kept.</small>
      <label>Start at second<input type="number" min="0" max="120" name="start_at" value="0"></label>
      <label>Depicted member’s handle, if applicable<input name="subject" placeholder="handle without @" pattern="[a-z0-9_]{3,24}"></label>
      <small>The named member can review the original source and revoke permission at any time. Only one subject is supported.</small>
      <label><input type="checkbox" name="synthetic"> My source contains synthetic media</label></details>
      ${ai||video?`<fieldset><legend>Creative engine</legend>
        <select name="generation" aria-label="Creative engine"><option value="standard">Local design tools</option>
        ${ai?'<option value="image">AI image per scene</option><option value="restyle">AI photo edit</option>':''}
        ${video?'<option value="video">AI video from text</option><option value="video_edit">AI video edit</option>':''}</select>
        <label>Optional visual direction · excluded from post<input name="instruction" maxlength="320" placeholder="Soft morning light, cool shadows"></label>
        <small>Generation uses text. Editing sends one source to a local model, including any original video audio. Only use objects or scenery for model edits.</small>
        <label><input type="checkbox" name="model_upload"> For AI editing, I authorize sending this source to the model and confirm it depicts no people.</label></fieldset>`:''}
      <label><input type="checkbox" name="rights" required> I hold the rights and have identified any person depicted. No face or voice cloning.</label>
      <button class="primary">Save private brief</button>
      <p><small>20 renders per day. A preview stays private until you approve publication.</small></p>
    </form></article>
    <section><h2>Projects · ${projects.length}</h2>${projects.map(showProject).join('')||'<article>Your previews and requests for permission will appear here.</article>'}</section></div>`
}
async function saveBrief(form,data){
  const files=[...form.elements.source.files]
  if(files.length>5||files.reduce((n,f)=>n+f.size,0)>2097152)throw Error('Use up to five files totaling 2 MiB.')
  const lines=data.brief.split('\n').filter(s=>s.trim())
  const count=Math.max(lines.length,files.length)
  if(count>5||lines.some(s=>s.length>160)||(!lines.length))throw Error('Use one to five lines, with at most 160 characters per line.')
  if(data.kind==='Poster'&&count>1)throw Error('Use one line and at most one image for a poster.')
  if(data.kind==='Carousel'&&count<2)throw Error('Use two or more lines or photos for a carousel.')
  const sources=await Promise.all(files.map(file=>new Promise((resolve,reject)=>{
    const reader=new FileReader()
    reader.onerror=()=>reject(reader.error)
    reader.onload=()=>resolve({mime:file.type,data:reader.result.split(',')[1]})
    reader.readAsDataURL(file)
  })))
  delete data.source
  if(data.kind==='Reel'){
    if(count*Number(data.pace)>15)throw Error('Shorten the scenes to fit 15 seconds.')
    data.pace=Number(data.pace)
    data.captions=!!data.captions
    if((files[0]?.type.startsWith('video/')||['video','video_edit'].includes(data.generation))&&data.motion!=='Still')
      throw Error('Set movement to Still when using video.')
  }else{delete data.pace;delete data.motion;delete data.captions}
  data.model_upload=!!data.model_upload
  return api('studio/brief',{...data,sources,subject:data.subject.trim()||null,start_at:+data.start_at,
    ai:!!data.ai,synthetic:!!data.synthetic,rights:!!data.rights})
}

function commentRows(comments,own){
  return comments.map(c=>`<p><b>@${esc(c.owner)}</b> ${esc(c.body)} ${own||c.owner===home.name?control('eraseComment','Delete',c.id):''}</p>`).join('')
}
function feedCard(p){
  const own=p.author===home.name
  return `<article class="post" data-expires="${p.expires||''}">
    <div class="row"><span class="tag">${esc(tr(p.kind))}</span><b>${esc(p.title)}</b><small>${when(p.published)}</small></div>
    <div class="row"><small>${p.pinned?'Pinned · ':''}${p.shared_by?'Reposted by @'+esc(p.shared_by)+' · ':''}${esc((p.interests||[]).join(' '))}</small></div>
    <h2>${esc(p.topic)}</h2><small>${esc(p.display)} · @${esc(p.author)}
      ${!pid&&mode==='personal'&&p.priority?' · '+tr(p.priority===2?'Friends':'following'):''}</small>
    <p class="body">${esc(p.body)}</p>
    ${p.photo?`<img decoding="async" class="postPhoto" src="/api/photos/post/${p.id}" alt="${esc(p.photo)}" loading="lazy">`:''}
    ${p.assets?gallery(p,p.assets):''}
    ${p.expires?`<p>${tr('Expires')} · ${when(p.expires)}</p>`:''}
    ${p.starts?`<div class="event">${when(p.starts)} · ${p.total} ${tr('Going')}
      ${p.starts*1000>Date.now()?control('rsvp',p.going?'Cancel RSVP':'Going',p.id,p.going):''}</div>`:''}
    <div class="row">${['Thanks','Support','Celebrate'].map(r=>control('react',tr(r)+' '+(p.counts[r]||0),p.id+':'+r,p.mine===r)).join('')}
    ${!p.expires&&!own?button('tip','Test tip ₹5',p.id):''}
    ${!p.expires&&!own?button(p.reposted?'undo':'repost',p.reposted?'Undo repost':'Repost in circle',p.id):''}
    ${!p.expires&&p.manager?button(p.pinned?'unpin':'pin',p.pinned?'Unpin':'Pin in circle',p.id):''}
    ${control('share','Copy link',p.id)}${own?control('delete','Delete',p.id):control('report',p.assets?'Report rights or abuse':'Report',p.id)}</div>
    ${p.expires?'':`<details><summary>${tr('Collection')} ${esc(p.folder||'')}</summary>
      <form class="inline" data-post="${p.id}" data-op="save"><input name="value" aria-label="${tr('Collection')}" required maxlength="40" value="${esc(p.folder||'')}">
      <button>${tr('Save')}</button>${p.folder?control('unsave','Remove',p.id):''}</form></details>`}
    <details ${pid?'open':''}><summary>${tr('Comments')} · ${p.comment_count??p.comments.length}</summary>
    <div id="comments-${p.id}">${commentRows(p.comments,own)}</div>
    ${p.comment_count>p.comments.length?button('olderComments','Older comments',p.id):''}
    <form class="inline" data-post="${p.id}" data-op="comment"><input name="value" required maxlength="500" aria-label="${tr('Comment')}"><button>${tr('Comment')}</button></form></details></article>`
}
function screening(posts){
  screenIndex=Math.max(0,Math.min(screenIndex,posts.length-1))
  return `<section id="screening" aria-label="${tr(mode)}">
    <div class="strip">${posts.map((p,i)=>button('screen',`${i+1} · @${p.author}`,i,i===screenIndex?'active':'')).join('')}</div>
    <div class="row">${screenIndex?button('screen','Previous item',screenIndex-1):''}
      <small role="status">${screenIndex+1} / ${posts.length}</small>
      ${screenIndex+1<posts.length?button('screen','Next item',screenIndex+1):''}</div>
    ${feedCard(posts[screenIndex])}</section>`
}
function livePosts(){
  return socialData.posts.filter(p=>!p.expires||p.expires*1000>Date.now())
}
function selectItem(index){
  const posts=livePosts()
  screenIndex=index
  $('screening').outerHTML=posts.length?screening(posts):'<p>Stories expired</p>'
  document.querySelector('#screening .active')?.focus({preventScroll:true})
}
if(document.documentElement)document.addEventListener('ended',e=>{
  if(e.target.closest?.('#screening')&&screenIndex+1<livePosts().length)selectItem(screenIndex+1)
},true)
function feedView(){
  const {folders,trends}=socialData
  feedPage=socialData.page??0
  const posts=livePosts()
  return `<section class="feed"><aside><article><h1>${tr(pid?'Shared post':'Feed')}</h1>
    <div class="row">${['personal','following','latest','stories','reels','reposts','events','attending','saved'].map(m=>control('mode',m,m,!pid&&m===mode)).join('')}</div>
    ${!pid && (mode==='personal'||mode==='latest')?`<small>${tr(mode==='personal'?'Ranked by pins, interests, friends and follows.':'Newest posts first.')}</small>`:''}
    ${!pid?`<form id="search"><label>Circle<select name="scope"><option value="">All circles</option>
      ${home.circles.map(c=>`<option value="${esc(c.id)}" ${feedScope===c.id?'selected':''}>${esc(c.title)}</option>`).join('')}</select></label>
      <label>Posted<select name="days">${[0,1,7,30].map(n=>`<option value="${n}" ${feedDays===n?'selected':''}>${n?'Last '+n+(n===1?' day':' days'):'Any time'}</option>`).join('')}</select></label>
      <input aria-label="${tr('Search')}" name="q" value="${esc(q)}" placeholder="Topic, #tag, @handle" maxlength="100"><button>${tr('Search')}</button></form>
    <details><summary>Personalize my feed</summary><form id="curation">
    <small>Up to 12 tags per list, separated by commas. Muting also filters Explore updates.</small>
    ${['interests','muted'].map(k=>`<label>${k==='muted'?'Mute tags':'My interests'}<input name="${k}" value="${esc((socialData.preferences?.[k]||[]).join(', '))}" placeholder="#music, #art"></label>`).join('')}
    <button>Save preferences</button></form></details>
    ${q||feedDays||feedScope||folder?control('resetSearch','Clear'):''}
    ${mode==='saved'?`<div class="row">${control('folder','All collections')}${folders.map(f=>button('folder',f,f,f===folder?'active':'')).join('')}</div>`:''}
    ${trends.length?`<details open><summary>${tr('Trending')} · ${feedDays===1?'1':'7'} d</summary><small>Recent contributors determine order. Counts show posts.</small><div class="row">${trends.map(([t,n])=>button('tag',t+' · '+n,t)).join('')}</div></details>`:''}`:''}
    </article>${circle?`<article>${momentForm('Event')}${momentForm('Story')}${button('tab','Create video story','Studio')}</article>`:''}</aside>
    <section>${!pid?`<p role="status">${socialData.matched??posts.length} posts · Page ${feedPage+1} of ${Math.max(1,Math.ceil((socialData.matched||0)/15))}${socialData.at_limit?' · More batches available':''}</p>`:''}${!pid&&posts.length&&['stories','reels'].includes(mode)?screening(posts):posts.map(feedCard).join('')}<div class="row">
      ${batches.length?button('backBatch','Previous batch'):''}
      ${!socialData.more&&socialData.cursor?button('nextBatch','Search next batch'):''}
      ${feedPage?button('feedPage','Previous',feedPage-1):''}
      ${socialData.more?button('feedPage','Next',feedPage+1):''}</div>
      <p class="end" ${socialData.more||socialData.cursor?'hidden':''}>${tr(posts.length?'End of feed':'No posts found')}</p></section></section>`
}
if(document.documentElement){
  const connectivity=()=>{$('offlineHint').hidden=navigator.onLine}
  window.addEventListener('offline',connectivity)
  window.addEventListener('online',connectivity)
  connectivity()
  const root=document.documentElement
  const read=key=>{try{return localStorage.getItem(key)}catch{return null}}
  const save=(key,value)=>{try{localStorage.setItem(key,value)}catch{}}
  lang=$('lang').value=['hi','kn'].includes(read('lang'))?read('lang'):'en'
  root.lang=lang
  const scheme=matchMedia('(prefers-color-scheme:dark)')
  const theme=()=>{root.dataset.theme=$('theme').value==='system'?(scheme.matches?'dark':'light'):$('theme').value}
  $('theme').value=['light','dark'].includes(read('theme'))?read('theme'):'system'
  theme()
  scheme.addEventListener('change',theme)
  $('theme').onchange=e=>{save('theme',e.target.value);theme()}
  $('lang').onchange=e=>{
    save('lang',root.lang=lang=e.target.value)
    if(home && !busy)render()
    else if(busy)return
    else login(Boolean($('register')))
  }
  window.addEventListener('hashchange',()=>{if(location.hash.startsWith('#post='))location.reload()})
  const expireVisible=()=>document.querySelectorAll('[data-expires]').forEach(el=>{
    if(el.dataset.expires && Number(el.dataset.expires)*1000<=Date.now()){
      if(el.closest('#screening'))selectItem(screenIndex)
      else el.remove()
    }
  })
  setInterval(()=>{if(!document.hidden)expireVisible()},1000)
  document.addEventListener('visibilitychange',()=>{if(!document.hidden)expireVisible()})
}

function esc(value) {
  return String(value).replace(/[&<>"']/g, c => ({
    '&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'
  })[c])
}
async function api(path, data, method = data ? 'POST' : 'GET') {
  if(globalThis.twinPreview)return twinPreview.request(path,data,method)
  const response = await fetch('/api/' + path, {
    method, headers:{'Content-Type':'application/json','X-Twin':'web'},
    body:data ? JSON.stringify(data) : undefined
  })
  const result = await response.json().catch(() => ({}))
  if (!response.ok) {
    if (response.status === 401) login()
    throw Error(typeof result.detail === 'string' ? result.detail : 'Check the fields and try again.')
  }
  return result
}
function button(action,title,id='',style='') {
  return `<button type="button" data-action="${action}" data-id="${esc(id)}" class="${style}" ${style==="active"?'aria-pressed="true"':""}>${esc(title)}</button>`
}
const growth=globalThis.createGrowth?.({api,button,esc,when})
function login(register=false) {
  $('jump')?.close()
  growth?.reset()
  globalThis.liveChat?.stop()
  workspace=null
  directory=null;notePages=[];board=null;insights=[];memberPage=0;searchMembers=''
  socialData=null
  safety = journal = editing = twin = home = circle = thread = null
  posts = messages = []
  dialog.close()
  dialog.innerHTML=''
  $('user').replaceChildren()
  app.innerHTML = `<div class="grid">
    <div class="hero"><small>Twinstagram · Early access</small>
      <h1>${tr('Find your people.')}</h1>
      <p>${tr('Ask for a hand, share a skill, or start a project with someone in your circle.')}</p>
    </div>
    <article><h2>${register?tr('Create your account'):tr('Welcome back')}</h2>
    ${code?'<p>A circle invitation is waiting.</p>':''}
    <form id="${register?'register':'login'}">
    <label>${tr('Handle')}<input name="name" required pattern="[a-z0-9_]{3,24}" autocomplete="username" placeholder="3–24 lowercase letters, digits or _"></label>
    <label>${tr('Password')}<input name="password" type="password" required minlength="12" maxlength="128" autocomplete="${register?'new':'current'}-password" placeholder="At least 12 characters"></label>
    ${register?`<label>${registration.invitation?'Beta invitation required':'Beta invitation if required'}<input name="enrollment" type="password" autocomplete="off" maxlength="128" ${registration.invitation?'required':''}></label>`:'<label>Authenticator code if enabled<input name="code" autocomplete="one-time-code" inputmode="numeric"></label>'+providerButtons('login')+button('keyLogin',tr('Use passkey'))+button('recover',tr('Account recovery'))}
    ${!register&&registration.email?button('sendReset','Email reset code')+button('finishReset','Use email code'):''}
    <div class="row"><button class="primary">${register?tr('Create account'):tr('Sign in')}</button>
    ${register?button('signin',tr('Sign in instead')):registration.paused?'<small>Registration is paused. Existing members can sign in.</small>':control('signup','Create account')}</div></form></article></div>`
}
async function refresh() {
  home = await api('home')
  if(pid)tab='Feed'
  if(tab==='Explore'){
    [directory,board,insights]=await Promise.all([
      api('directory?'+new URLSearchParams({q:searchMembers,page:memberPage})),
      api('explore?'+new URLSearchParams({q:searchMembers,...notePages.at(-1)})),
      api('creator/analytics')
    ])
  }
  if(['Feed','People'].includes(tab)) socialData=await api('social?'+new URLSearchParams({mode,q,folder,pid,scope:feedScope,days:feedDays,page:feedPage,...batches.at(-1)}))
  circle = home.circles.find(c => c.id === circle?.id) || home.circles[0]
  if ((code || !circle) && !['Memory','Safety','Feed','People','Explore','Career','Wellbeing'].includes(tab)) tab = 'Circles'
  if(tab==='Memory'){
    const [cards,brief]=await Promise.all([api('memory'),api('brief')])
    journal={...cards,brief}
  }
  if(tab==='Memory' && editing && !journal.cards.some(c=>c.id===editing)) editing=null
  if(tab==='Safety') safety=await api('security')
  if(growth)await growth.load(tab,home)
  if (tab === 'Studio') workspace=await api('studio')
  if(tab==='Twin'){
    const [matches,intelligence,brief]=await Promise.all([api('twin'),api('intelligence'),api('brief')])
    twin={...matches,intelligence,brief}
  }
  if(tab==='Canvas'){
    [journal,posts]=await Promise.all([api('memory'),api('circles/'+circle.id)])
  }
  if (tab === 'Inbox' && thread) {
    if (home.intros.some(i => i.id===thread && i.state==="accepted") || home.circles.some(c=>"g."+c.id===thread)) messages = await api('chat/'+thread)
    else thread = null
  }
  render()
}
const icons={
  Feed:'M3 10 12 3l9 7v11h-7v-7h-4v7H3Z',
  Explore:'M20 20l-5-5M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0',
  Studio:'M3 6h18v13H3zM10 10l5 2.5-5 2.5z',
  People:'M14 7a4 4 0 1 1-8 0 4 4 0 1 1 8 0M3 21a7 7 0 0 1 14 0M18 4q6 4 0 7m1 4q3 1 3 5',
  Canvas:'M4 20l1-5L17 3l4 4L9 19ZM14 6l4 4',
  Twin:'M12 2Q13 11 22 12Q13 13 12 22Q11 13 2 12Q11 11 12 2Z',
  Memory:'M4 6h16v15l-8-4-8 4ZM6 3h12',
  Circles:'M15 10a6 6 0 1 1-12 0 6 6 0 1 1 12 0M21 14a6 6 0 1 1-12 0 6 6 0 1 1 12 0',
  Inbox:'M3 4h18v14H9l-6 4ZM8 9h8m-8 4h5',
  Career:'M3 7h18v13H3ZM9 7V4h6v3M3 12h18m-9 0v2',
  Wellbeing:'M12 21 4 13C-2 6 6 0 12 7 18 0 26 6 20 13Z',
  Safety:'M12 2 4 5v6q0 7 8 11 8-4 8-11V5ZM9 12l2 2 4-5'
}
function destination(t,count){
  const label=tr(t)+(count?' · '+count:'')
  return `<button type="button" data-action="tab" data-id="${t}" aria-pressed="${t===tab}" class="${t===tab?'active':''}">
    <svg aria-hidden="true" width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"><path d="${icons[t]}"/></svg>${esc(label)}</button>`
}
function openJump(){
  if(!home||busy||dialog.open)return
  const input=$('jumpQuery'),list=$('jumpResults')
  const update=()=>{
    const names=Object.keys(icons).filter(t=>(t+' '+tr(t)).toLowerCase().includes(input.value.trim().toLowerCase()))
    list.innerHTML=names.map(t=>button('jumpTo',tr(t),t)).join('')||'<p role="status">No matching sections</p>'
  }
  input.value=''
  input.oninput=update
  input.onkeydown=e=>{
    if(e.key==='Enter')list.querySelector('button')?.click()
    if(e.key==='ArrowDown')list.querySelector('button')?.focus()
  }
  $('jump').onclose=()=>list.replaceChildren()
  $('jumpClose').onclick=()=>$('jump').close()
  update()
  $('jump').showModal()
  input.focus()
}
document.addEventListener('keydown',e=>{
  if(home&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!dialog.open){
    e.preventDefault()
    openJump()
  }
})
function render() {
  globalThis.liveChat?.stop()
  $('user').innerHTML = '@'+esc(home.name)+(globalThis.twinPreview?button('resetPreview','Reset preview'):control('logout','Sign out'))
  const count = home.intros.filter(i=>i.author===home.name && i.state==='pending').length
  const options = home.circles.map(c=>`<option value="${c.id}" ${c.id===circle.id?'selected':''}>${esc(c.title)}</option>`).join('')
  const badges = {Inbox:count, Twin:home.unread,Career:home.openings}
  app.innerHTML = `<div class="workspace"><div class="rail-shell">
    <button type="button" id="allSections" aria-expanded="false" aria-controls="sections">${tr('Menu')} ☰</button>
    <nav id="sections" class="rail" aria-label="Workspace">
    <button type="button" id="jumpOpen" aria-haspopup="dialog">Go to…</button>
    ${Object.keys(icons).map(t=>destination(t,badges[t])).join('')}
    <a href="./pocket.html">${tr('Pocket')}</a><a href="./orbit.html">${tr('Orbit')}</a><a href="./support.html">${lang==='en'?'Support':tr('Help')}</a>
    ${control('refresh','Refresh')}
    ${tab==='Canvas' && circle?`<select aria-label="Current circle" id="select">${options}</select>`:''}</nav></div><div class="workspace-body">
    ${tab==='Explore'?explore():tab==='Career'?growth.view():tab==='Wellbeing'?growth.wellness():tab==='Feed'?feedView():tab==='Studio'?studioView():tab==='People'?peopleView():tab==='Canvas'?canvas():tab==='Circles'?circles():tab==='Twin'?twinView():tab==='Memory'?memoryView():tab==='Safety'?safetyView():inbox()}</div></div>`
  if(document.documentElement){
    $('jumpOpen').onclick=openJump
    const active=app.querySelector('.rail .active')
    const rail=active.parentElement
    const center=()=>{rail.scrollLeft=active.offsetLeft+(active.offsetWidth-rail.clientWidth)/2}
    center()
    requestAnimationFrame(()=>{if(rail.isConnected)center()})
    $('allSections').onclick=e=>{
      const expanded=rail.classList.toggle('expanded')
      e.currentTarget.setAttribute('aria-expanded',String(expanded))
      if(!expanded)center()
    }
    rail.scrollTop=active.offsetTop<rail.clientHeight?0:active.offsetTop-rail.clientHeight/2
  }
  if(tab==='Inbox')globalThis.liveChat?.open(thread,home.name,messages,api)
  if ($('thread')) $('thread').scrollTop = $('thread').scrollHeight
}
const protections={
  models:['AI model requests','Controls your new writing, embedding, note, résumé and Studio model jobs. Requests already sent may finish.'],
  automation:['Automated messages','Disabling stops daily briefs and revokes approved replies and follow-ups. Turning this back on requires new approvals.'],
  requests:['Friend requests','Controls new invitations. Pending requests and friendships stay unchanged.'],
  followers:['New followers','Existing followers stay connected. Use Block to restrict an account.']
}
function protectionControls(s){
  return Object.entries(protections).map(([id,[label,help]])=>{
    const off=s.restricted.includes(id)
    return `<details open><summary>${label} · ${off?'Off':'On'}</summary>
      <p>${help}</p>${button('setRestriction',(off?'Enable ':'Disable ')+(id==='models'?'AI model requests':label.toLowerCase()),id)}</details>`
  }).join('')
}
function decision(item){
  return [item.state,item.decision,item.resolution].filter(Boolean).map(esc).join(' · ')
}
function reviewReason(id){
  return `<label>Policy reason for hiding or upholding
    <select id="reason-${esc(id)}"><option value="">Choose a reason</option>
    ${['Spam','Harassment','Impersonation','Privacy violation','Unsafe content','Other'].map(r=>`<option>${r}</option>`).join('')}</select></label>`
}
function safetyView(){
  const s=safety
  return `<div class="hero"><small>Account · @${esc(home.name)}</small><h1>${tr('Safety & privacy')}</h1>
    <p>Review access, manage blocks and control your data.</p></div>
    <div class="grid"><div><article><h2>${tr('Sign-in protection')}</h2>
    <p>Authenticator ${s.factors[0]?.active?'enabled':'off'}</p>
    <div class="row">${s.factors[0]?.active?button('remove-factor','Disable authenticator'):
    button('setup','Set up authenticator')+button('activate','Confirm code')}
    ${button('passkey','Add passkey')+providerButtons('link')}</div>
    ${s.logins.map(l=>button('unlink','Remove '+l.provider,l.id)).join('')}</article>
    <article><h2>${tr('Devices')}</h2>${button('revokeOthers','Sign out all other devices')}${s.devices.map(d=>`<p>${esc(d.label)}</p>${d.current?'Current session':button('revoke','Sign out device',d.id)}`).join('')}</article>
    ${registration.email||s.verified_email?`<article><h2>Recovery email</h2>
      <p>${s.verified_email?'Address verified.':'No verified address.'} Email recovery still requires your authenticator if enabled.</p>
      ${registration.email?button('bindEmail','Send verification code')+button('verifyEmail','Verify address'):''}
      ${button('removeEmail','Clear recovery email')}</article>`:''}
    <article><h2>AI and privacy controls</h2>${protectionControls(s)}</article>
    <article><h2>${tr('Your data')}</h2><p>Export a JSON copy or permanently delete your account. Deletion removes posts and their chats. Shared circles transfer to the next member by handle.</p>
    ${button('export','Download data')}${button('deleteAccount','Delete account')}</article></div>
    <div><article><h2>${tr('Blocked accounts')}</h2>
    ${s.blocks.map(b=>button('unblock','Unblock @'+b.target,b.target)).join('')||'No blocked accounts'}</article>
    <article><h2>My reports</h2>
    ${s.submitted.map(r=>`<p>Case ${esc(r.id.slice(0,8))} · ${r.submitted_at?when(r.submitted_at)+" · ":""}${decision(r)}</p>`).join('')||'No reports submitted'}</article>
    <article><h2>${tr('Moderation decisions')}</h2>
    ${s.decisions.map(d=>`<p>${esc(d.topic)} · ${decision(d)}</p>${d.state==='hidden'?button('appeal','Appeal',d.id):''}`).join('')||'No decisions'}</article>
    ${s.queue.map(r=>`<article><h2>Review · @${esc(r.author)}</h2><p>${esc(r.body)}</p><p>Report · ${esc(r.reason)}</p>
    ${r.decision?`<p>Original decision · ${esc(r.decision)}</p>`:''}${reviewReason(r.id)}
    ${r.state==='open'?button('hideReport','Hide post',r.id)+button('dismiss','Dismiss report',r.id):
    `<p>Appeal · ${esc(r.appeal)}</p>`+button('restoreReport','Restore post',r.id)+button('uphold','Uphold decision',r.id)}</article>`).join('')}
    <article><h2>${tr('Activity')}</h2>${s.events.map(e=>`<p>${esc(e.action)} · ${new Date(e.created*1000).toLocaleString()}</p>`).join('')}</article></div></div>`
}

function askSecret(label,autocomplete='current-password'){
  return new Promise(resolve=>{
    const modal=document.createElement('dialog')
    modal.innerHTML=`<form method="dialog"><label>${esc(label)}<input type="password" autocomplete="${autocomplete}" required></label><button>Continue</button></form>`
    modal.addEventListener('submit',e=>{
      e.preventDefault()
      e.stopPropagation()
      modal.close('ok')
    })
    modal.addEventListener('close',()=>{
      const value=modal.returnValue==='ok'?modal.querySelector('input').value:null
      modal.remove()
      resolve(value)
    })
    document.body.append(modal)
    modal.showModal()
  })
}
async function proof(){
  if(globalThis.twinPreview)twinPreview.requiresServer()
  const password=await askSecret('Confirm your account password')
  if(!password)throw Error('Cancelled')
  return {password,code:prompt('Authenticator code if enabled, otherwise leave blank')||''}
}
async function passkey(link){
  if(!window.PublicKeyCredential || !PublicKeyCredential.parseRequestOptionsFromJSON)
    throw Error('This browser does not support passkey JSON options.')
  const base=link?'link/passkey/':'login/passkey/'
  const options=await api(base+'begin',link?await proof():{})
  const credential=link?
    await navigator.credentials.create({publicKey:PublicKeyCredential.parseCreationOptionsFromJSON(options)}):
    await navigator.credentials.get({publicKey:PublicKeyCredential.parseRequestOptionsFromJSON(options)})
  const result=credential.toJSON()
  if(!link)result.code=$('login').elements.code.value
  await api(base+'finish',result)
}

function circles() {
  return `<div class="grid"><div><div class="hero"><small>${tr('Invite only')}</small><h1>${tr('Your circles')}</h1>
    <p>${tr('Everyone who joins can read the circle’s existing posts.')}</p></div>
    ${home.circles.map(c=>`<article><h2>${esc(c.title)}</h2><p>${c.size} members · @${esc(c.owner)}</p>
      <div class="row">${button('open',tr('View canvas'),c.id,'primary')}
      ${c.invite?button('rotate',tr('Replace link'),c.id)+button('evict',tr('Remove member'),c.id):''}</div>
      ${c.locked?'<p>Invitations paused</p>':''}<p class="body">${esc(c.guidelines||'')}</p>
      ${c.invite?`<details><summary>Circle settings</summary><form id="rules-${c.id}" data-rules="${c.id}">
        <label>Community guidelines<textarea name="guidelines" maxlength="500">${esc(c.guidelines||'')}</textarea></label>
        <label><input type="checkbox" name="locked" ${c.locked?'checked':''}> Pause new members</label><button>Update circle</button>
      </form></details><label>${tr('Invite link · Share privately')}<input readonly value="${esc(location.origin)}/#invite=${c.invite}"></label><small>On a local server this link works only on the same computer.</small>`:''}
      </article>`).join('')}</div><div>
    <article><h2>${tr('Join a circle')}</h2><form id="join"><label>${tr('Invite link or code')}<input name="code" required value="${esc(code)}"></label><button class="primary">${tr('Join circle')}</button></form></article>
    <article><h2>${tr('Start a circle')}</h2><form id="create"><label>${tr('Circle name')}<input name="title" required maxlength="42" placeholder="Weekend builders"></label><button class="primary">${tr('Create circle')}</button></form></article>
    </div></div>`
}
const expiresSoon=c=>c.expires*1000-Date.now()<=7*86400000
function filterCards(){
  const terms=$('cardSearch').value.normalize('NFC').toLowerCase().trim().split(/\s+/)
  const kind=$('cardKind').value
  let visible=0
  for(const el of document.querySelectorAll('[data-card-index]')){
    const c=journal.cards[Number(el.dataset.cardIndex)]
    const text=(el.querySelector('.tag').textContent+' '+c.detail).normalize('NFC').toLowerCase()
    el.hidden=($('dueOnly').checked&&!expiresSoon(c))||!!(kind&&kind!==c.kind)||!terms.every(t=>text.includes(t))
    if(el.hidden)el.querySelector('.forgetChoice').checked=false
    else visible++
  }
  $('cardCount').textContent=visible+' of '+journal.cards.length+' details'
}
document.addEventListener('input',e=>{
  if(['cardSearch','cardKind','dueOnly'].includes(e.target.id))filterCards()
})
function duplicateCards(){
  const seen=new Set()
  return [...journal.cards].reverse().sort((a,b)=>a.expires-b.expires).filter(c=>{
    const key=JSON.stringify([c.scope,c.kind,c.detail])
    if(seen.has(key))return true
    seen.add(key)
    return false
  })
}
function memoryView() {
  const selected = journal.cards.find(c=>c.id===editing)
  const options = (values,active) => values.map(v=>
    `<option ${v===active?'selected':''}>${esc(v)}</option>`).join('')
  const circleName = id => home.circles.find(c=>c.id===id)?.title || 'All circles'
  return `<div class="hero"><small>Private memory · ${journal.paused?'Paused':'Available'} · ${journal.cards.length}/24</small>
    <h1>${tr('What should Twin remember?')}</h1>
    <p>${tr('Save what matters. Choose exactly which details to share in each post.')}</p></div>
    ${dailyBrief()}<div class="grid"><div>
    ${selected?'':`<article><details><summary>Find memories in my notes</summary>
      <p>Paste your own notes. Find suggestions runs in this browser. Optional model classification sends only the lines you confirm to the server’s local model. Review each suggestion before saving.</p>
      <label>Notes<textarea id="notes" maxlength="6000"></textarea></label>
      ${button('extract','Find suggestions')}
      ${home.generation&&!journal.paused?button('modelNotes','Classify lines with local AI'):''}<div id="suggestions"></div></details></article>`}
    <article><h2>${selected?'Edit memory':'New memory'}</h2>
      <form id="card">
      <label>${tr('Category')} <select name="kind">${options(['Goal','Skill','Project'],selected?.kind)}</select></label>
      <label>${tr('Detail')}<textarea required name="detail" maxlength="180" rows="2" placeholder="Review Kannada captions for my prototype">${esc(selected?.detail || '')}</textarea></label>
      <label>Available for drafts in <select name="scope"><option value="">All circles</option>
      ${home.circles.map(c=>`<option value="${c.id}" ${selected?.scope===c.id?'selected':''}>${esc(c.title)}</option>`).join('')}</select></label>
      <label>Keep from today <select name="days">${[7,30,90].map(n=>`<option value="${n}" ${n===30?'selected':''}>${n} days</option>`).join('')}</select></label>
      <div class="row"><button class="primary">${selected?'Save changes':'Remember this'}</button>
      ${selected?button('cancelEdit','Cancel'):''}</div></form>
      <p class="body"><small>Editing or forgetting removes pending drafts using this memory. Published posts remain visible. Use sample data on this local server.</small></p>
    </article>
    <article><h2>${tr('Writing preferences')}</h2>${journal.learned?`<p>Learned tone · ${esc(journal.learned.tone)} until ${when(journal.learned.expires)}. While enabled, this overrides the preference below. Manage it in Twin.</p>`:''}<form id="tone">
      <label>Assisted drafts <select name="tone">${options(['Neutral','Warm','Direct','Professional'],journal.tone)}</select></label>
      <label><input type="checkbox" name="paused" ${journal.paused?'checked':''}> Pause memory and tone</label>
      <p><small>Pausing removes pending drafts that include memory details. Discovery has its own controls.</small></p>
      <button>${tr('Save preferences')}</button></form></article>
    </div><div>
      <h2>${tr('Saved details')}</h2>${duplicateCards().length?button('consolidate','Review duplicates · '+duplicateCards().length):''}
      ${journal.cards.length>1&&!journal.paused?`<article>${button('overlap','Review similar details')}
        <div id="overlaps" role="status"></div></article>`:''}
      ${journal.cards.length?`<article>
        <label>Search saved details<input id="cardSearch" type="search" autocomplete="off" maxlength="180"></label>
        <label>Category<select id="cardKind"><option value="">All categories</option>${options(['Goal','Skill','Project'])}</select></label>
        <label><input type="checkbox" id="dueOnly"> Expiring within a week (${journal.cards.filter(expiresSoon).length})</label>
        <small role="status" id="cardCount"></small>
        ${button('forgetSelected','Forget selected')}</article>`:''}
      ${journal.cards.map((c,i)=>`<article data-card-index="${i}">
        <label><input type="checkbox" class="forgetChoice" value="${esc(c.id)}"> Select for removal</label><span class="tag">${esc(c.kind)} · ${esc(circleName(c.scope))}</span>
        <p class="body">${esc(c.detail)}</p>${briefOptions(c)}
        <p><small>${c.pending?c.pending+' linked pending draft(s) · ':''}${expiresSoon(c)?'Review soon · ':''}Expires ${when(c.expires)}</small></p>
        <div class="row">${expiresSoon(c)?button('renewCard','Keep for 30 days',c.id):''}${button('editCard','Edit',c.id)}${button('forgetCard','Forget',c.id)}</div></article>`).join('') ||
        '<article>Start with one goal or skill. Twin only remembers what you save here.</article>'}
      <article><details><summary>${tr('Recent memory activity')}</summary>
        ${journal.events.map(e=>`<p>${esc(e.action)}<br><small>${new Date(e.created*1000).toLocaleString()}</small></p>`).join('') || 'No activity yet.'}
        </details><div class="row"><a href="${globalThis.twinPreview?twinPreview.memoryUrl():'/api/memory'}" download="twinstagram-memory.json">${tr('Export memory')}</a>
        ${button('clearCards','Clear memory')}</div></article>
    </div></div>`
}

function dailyBrief(){
  const b=journal.brief
  if(!b?.card)return ''
  const card=journal.cards.find(c=>c.id===b.card)
  if(!card)return ''
  const room=home.circles.find(c=>c.id===b.circle)
  return `<article id="dailyBrief">
    <small>Private daily brief · ${esc(room?.title)} · ${esc(b.kind)}s</small>
    <h2>${esc(card.detail)}</h2>
    <p>${b.refreshed?esc(b.engine)+' ranking · '+when(b.refreshed):'Waiting for the next worker run'} · Ends ${when(b.expires)}</p>
    ${b.items.map(p=>`<section class="permission"><strong>${esc(p.topic)}</strong>
      <p>@${esc(p.author)} · ${esc(p.reason)}</p>
      <div class="row">${p.vote===1?'<small>Marked helpful</small>':button('briefUp','Helpful',p.id)}
      ${button('briefDown','Hide suggestion',p.id)}</div></section>`).join('')||(b.refreshed?'<p>No matches right now.</p>':'')}
    <p>Ratings guide the next local ranking. Stopping removes this brief and its ratings.</p>
    <p>${b.due>=b.expires?'This brief ends before the next scheduled run.':b.due*1000<=Date.now()?'Local refresh queued':'Next local refresh · '+when(b.due)}</p>
    ${button('resetBrief','Clear ratings')}
    <div class="row">${button('open','Open circle',b.circle)}${button('briefNow','Refresh locally')}
    ${home.embedding?button('briefModel','Try semantic ranking'):''}${button('briefStop','Stop brief')}</div>
  </article>`
}

function briefOptions(c){
  if(journal.paused||journal.brief?.card||!home.circles.length)return ''
  const rooms=home.circles.filter(r=>!c.scope||c.scope===r.id)
  return `<details><summary>Daily brief from this memory</summary>
    <p>Choose one circle. Twin checks recent topics locally every day for up to seven days or until this memory expires. Only you see the results. No messages are sent.</p>
    <label>Circle<select id="room-${esc(c.id)}">${rooms.map(r=>`<option value="${esc(r.id)}">${esc(r.title)}</option>`).join('')}</select></label>
    <label>Look for<select id="kind-${esc(c.id)}"><option value="Offer">Offers</option><option value="Request">Requests</option></select></label>
    ${button('briefStart','Start private brief',c.id)}</details>`
}

function draftTone(kind){
  return journal.learned?.intents?.[kind]||journal.learned?.tone||journal.tone
}
document.addEventListener('change',e=>{
  if(e.target.matches('#compose [name=kind]')&&$('draftTone'))$('draftTone').textContent=draftTone(e.target.value)
})
function memoryOptions() {
  if(journal.paused) return '<small>Memory is paused.</small>'
  const cards=journal.cards.filter(c=>c.expires*1000>Date.now() && (!c.scope || c.scope===circle.id))
  return `<details><summary>Include saved details · <span id="draftTone">${esc(draftTone("Request"))}</span> tone</summary>
    <small>Check Twin assistance above. Selected details appear word for word in the post. Choose up to three.</small>
    ${home.generation?'<label><input type="checkbox" name="ground"> Send only the checked details to the server’s local model for this draft. They will also be appended to the post.</label>':''}
    ${cards.map(c=>`<label><input type="checkbox" name="memory" value="${c.id}"> ${esc(c.kind)} · ${esc(c.detail)}</label>`).join('') ||
      '<p>Save a detail in Memory to use it here.</p>'}</details>`
}

function canvas() {
  return `<div class="hero"><small>Connection canvas · ${circle.size} members</small>
    <h1>${esc(circle.title)}</h1><p>${tr('What could you help someone with today?')}</p></div>
    <div class="grid"><div><article><h2>${tr('Twin studio')}</h2>
    <form id="compose"><label>${tr('Intent')} <select name="kind"><option value="Request">${tr('Request')}</option><option value="Offer">${tr('Offer')}</option><option value="Update">${tr('Update')}</option></select></label>
    <label>${tr('Topic')}<input name="topic" required maxlength="42" placeholder="Kannada"></label>
    <label>${tr('Message')}<textarea required name="body" maxlength="1200" placeholder="I need someone to review captions for my prototype."></textarea></label>
    <label><input name="assist" type="checkbox"> ${tr('Help me phrase it with Twin')}</label>
    ${photoInput()}${memoryOptions()}
    ${!journal.paused?button('recall','Find my earlier posts')+'<div id="earlier" aria-live="polite"></div>':''}
    ${journal.cards.length&&!journal.paused?button('retrieve','Suggest relevant memories')+(home.embedding?button('semantic','Search with local embeddings'):'')+'<div id="retrieved" role="status"></div>':''}
    <button class="primary">${tr('Preview for')} ${esc(circle.title)}</button></form></article>
    <small>Suggestions pair requests and offers with the same topic. Your posts stay in this circle.</small></div>
    <div>${posts.map(p=>`<article><div class="row"><span class="tag">${p.kind}</span>
      <strong>${esc(p.topic)}</strong></div>
      <p class="body">${esc(p.body)}</p><p><small>@${esc(p.author)} · ${p.engine}</small></p>
      ${p.matched?'<p class="tag match">Matches your topic and opposite intent</p>':''}
      <div class="row">${p.author===home.name?button('delete','Remove',p.id):
        p.state?'<small>Introduction '+p.state+'</small>':button('connect','Request introduction',p.id,'primary')}${p.author===home.name?'':button('block','Block',p.author)+button('report','Report',p.id)}</div></article>`).join('') ||
      '<article><h2>Start the conversation</h2>Post a request or an offer, then invite someone from Circles.</article>'}
      <small>Up to 20 recent posts · You’re caught up.</small></div></div>`
}
function controlPanel(){
  const {style,partners,pairing,grants,receipts}=twin.intelligence
  const chats=home.intros.filter(i=>i.state==='accepted')
  const label=i=>'@'+(i.author===home.name?i.guest:i.author)+' · '+i.topic
  return `<article class="automation">
    <h2>Twin controls</h2>
    ${twin.profile&&!twin.profile.paused&&!twin.profile.expired?`<details><summary>Opportunity shortlist</summary>
      <p>Compare your active topics and career skills with circle roles. All-circle searches also include your current job watch. This stays on the server and sends no applications.</p>
      ${button('rankRoles','Find opportunities')}<div id="rankedRoles" aria-live="polite"></div></details>`:''}
    <div class="row"><span class="tag">${grants.length} active permissions</span>
    ${grants.length?button('stopGrant','Stop all messages','all')+button('runGrant','Run next due task'):''}</div>
    ${grants.map(g=>`<section class="permission">
      <strong>${esc(label(chats.find(i=>i.id===g.intro)||{author:'Unavailable',topic:''}))}</strong>
      <p>${g.mode==='plan'?'Follow up after '+esc(g.phrase)+' quiet minutes':g.mode==='once'?'One scheduled message':(g.mode==='context'?'Latest question':'Exact reply')+' · '+esc(g.phrase)} · ${g.remaining} left · ${g.pending} queued</p>
      <p class="body">${g.steps?g.steps.slice(2-g.remaining).map(esc).join('<br>'):esc(g.reply)}</p><small>Expires ${when(g.expires)} · ${esc(g.id.slice(0,7))}</small>
      ${button('stopGrant','Revoke',g.id)}</section>`).join('')}
    <details><summary>Authorize a message</summary>
      <p>Only standard direct chats are eligible. Messages are readable by the server. The worker runs approved tasks while you are away.</p>
      ${chats.length?`<form id="grant">
      <label>Recipient and conversation<select required name="intro"><option value="">Choose a chat</option>
      ${chats.map(i=>`<option value="${esc(i.id)}">${esc(label(i))}</option>`).join('')}</select></label>
      <label>Exact incoming text for automatic replies<input maxlength="80" name="phrase"></label>
      <small>Leave blank to send one scheduled message. Replies normally require an exact match.</small>
      <label><input type="checkbox" name="context"> Answer only if this is still the latest message. Ignore case and spacing.</label>
      <label>Exact message to send<textarea name="reply" required maxlength="400"></textarea></label>
      <label>Delay in minutes for one scheduled message<input type="number" name="delay" required value="0" min="0" max="1439"></label>
      <label>Maximum sends, 1 for scheduled messages<input type="number" name="limit" required value="1" min="1" max="3"></label>
      <label>Expires in minutes<input type="number" name="minutes" required min="1" max="1440" value="60"></label>
      <button class="primary">Review permission</button></form>`:'<p>Accept an introduction in Inbox first.</p>'}
    </details>
    ${chats.length?`<details><summary>Plan a follow-up</summary>
      <p>Approve both messages. The worker stops if either person sends anything else after approval. Only standard chat is supported. The plan expires 30 minutes after the planned delay.</p>
      <form id="plan"><label>Accepted conversation<select required name="intro"><option value="">Choose a chat</option>
      ${chats.map(i=>`<option value="${esc(i.id)}">${esc(label(i))}</option>`).join('')}</select></label>
      <label>First message<textarea required name="first" maxlength="400"></textarea></label>
      <label>Follow-up if quiet<textarea required name="followup" maxlength="400"></textarea></label>
      <label>Wait in minutes<input type="number" min="5" max="720" value="60" required name="wait"></label>
      <button>Review both messages</button></form></details>`:''}
    <details><summary>Writing style · ${style?esc(style.tone):'Off'}</summary>
      ${style?`<p>Using ${style.samples} examples · ${esc(style.brevity)} sentences · ${esc(style.expression)} punctuation until ${when(style.expires)}. This overrides your manual tone on assisted drafts.</p>${button('option','Forget learned tone','forget-style')}`:''}
      ${style?Object.entries(style.intents).map(([kind,tone])=>`<p>${esc(kind)} · ${esc(tone)}</p>`).join(''):''}
      <small>Optionally prefix at least two examples per intent with Request:, Offer: or Update: to learn separate tones.</small>
      <form id="examples"><label>Paste 2–8 examples of your own writing, one per line<textarea name="samples" required maxlength="4008"></textarea></label>
      <label><input type="checkbox" name="consent" required> Use these examples to infer my tone for 30 days. Store tone, length and punctuation preferences with the example count. Your examples are discarded.</label>
      <button>Learn my tone</button></form>
    </details>
    <details ${pairing?'open':''}><summary>Twin matching · ${pairing?'On':'Off'}</summary>
      <p>Other opted-in members of shared circles can see your handle and matching interests. Saving new topics disables matching.</p>
      ${pairing?button('option','Stop sharing matches','unpair'):twin.profile&&!twin.profile.paused&&!twin.profile.expired?button('option','Allow matching for 7 days','pair'):'<small>Save active topics first.</small>'}
      ${pairing?`<form id="formats"><p>Pick any formats you are open to. Only a mutually selected format is suggested in a two-way exchange. Uncheck all to clear.</p>
        ${['Written feedback','15-minute chat','Pair session'].map(format=>`<label><input type="checkbox" name="choice" value="${format}" ${twin.intelligence.formats.includes(format)?'checked':''}> ${format}</label>`).join('')}
        <button>Save formats</button></form>`:''}
      ${(twin.intelligence.exchanges||[]).map(x=>`<section class="permission">
        <strong>Exchange with @${esc(x.peer)} · ${esc(x.circle)}</strong>
        <p>You can offer ${esc(x.give.join(', '))}. They can offer ${esc(x.receive.join(', '))}.</p>
        ${x.format?`<p>Shared preference · ${esc(x.format)}</p>`:''}
        ${button('exchange','Prepare a message',x.intro)}<small>Review in the follow-up form before approving.</small></section>`).join('')}
      ${partners.map(p=>`<p><b>@${esc(p.name)}</b> · ${esc(p.circle)} · ${esc(p.topics.join(', '))}</p>`).join('')}
    </details>
    <details><summary>Action history</summary>${receipts.map(r=>`<p><small>${when(r.created)} · ${esc(r.permission.slice(0,7))}</small> ${esc(r.action)} ${r.message_seq?'#'+r.message_seq:''}</p>`).join('')||'No actions yet.'}</details>
  </article>`
}

function nextStep(p,alerts,matches){
  const b=twin.brief
  const prompt=!p?'Choose the skills you want to learn or share.':
    p.paused||p.expired?'Review discovery settings before looking for new matches.':
    alerts.length?'Review your new matches before requesting an introduction.':
    matches.length?'Choose a match and review what you have in common.':
    'Try a broader topic or create a request in your circle.'
  return `<article class="nextStep"><div><small>${tr('Your Twin')} · Daily brief</small>
    <h2>${prompt}</h2><p>${b.card?`Daily brief · ${b.items.length} suggestions · ${b.refreshed?when(b.refreshed):'Queued'}`:'Choose a memory to build a private daily brief.'}</p></div>
    ${button('reviewBrief',b.card?'Review brief':'Choose a memory','','primary')}</article>`
}
function twinView() {
  const {profile:p, matches, hidden, alerts=[]} = twin
  const recent = new Set(alerts.map(m=>m.id))
  const suggestions = matches.filter(m=>!recent.has(m.id))
  const status = !p ? 'Set up discovery' : p.expired ? 'Expired' : p.paused ? 'Paused' : 'Active'
  const options = home.circles.map(c =>
    `<option value="${c.id}" ${p?.scope===c.id?'selected':''}>${esc(c.title)}</option>`).join('')
  const empty = !p ? 'Add a topic to find a collaborator.' :
    p.expired ? 'Save your topics again to renew discovery.' :
    p.paused ? 'Resume when you want to see suggestions again.' :
    'No matching posts yet. Try a shorter topic or check back after someone posts.'
  return `<div class="hero"><small>${tr('Your Twin')} · ${tr(status)}</small>
    <h1>${tr('Find a collaborator')}</h1><p>${tr('See who can help and who could use your skills.')}</p></div>
    <div class="stats"><div><b>${matches.length}</b> ${tr('Matches')}</div><div><b>${alerts.length}</b> ${tr('Alerts')}</div><div><b>${home.circles.length}</b> ${tr('Circles')}</div></div>
    ${nextStep(p,alerts,matches)}<div class="grid"><article><h2>${tr('Private topics')}</h2>
    <small>${tr('Only you see these settings. Enter up to eight topics per field, separated by commas.')}</small>
    <form id="preferences">
      <label>${tr('I’m looking for')}<input name="seeking" maxlength="350" value="${esc(p?.seeking.join(', ') || '')}" placeholder="Kannada, caption review"></label>
      <label>${tr('I can offer')}<input name="offering" maxlength="350" value="${esc(p?.offering.join(', ') || '')}" placeholder="Python, design"></label>
      <label>${tr('Look in')} <select name="scope"><option value="">${tr('All my circles, including future ones')}</option>${options}</select></label>
      <div class="row"><button class="primary">${tr('Save for 30 days')}</button>
        ${p && !p.expired?button(p.paused?'resume':'pause',p.paused?'Resume':'Pause'):''}</div>
    </form>
    <p class="body"><small>Saving renews discovery for 30 days and clears unread alerts. Paused settings stay paused. Topics remain saved after expiry until you forget them.</small></p>
    ${p?`<div class="row">${button('forget','Forget topics')}${hidden?button('restore','Restore hidden ('+hidden+')'):''}</div>`:''}
    ${p?`<hr><h2>${tr('Match alerts')}</h2>
      <p><small>Get a private badge for new matching posts and events while you’re away. Pausing stops new alerts. Turning alerts off clears the badge and unread list.</small></p>
      ${p.watching?button('stop','Turn off alerts'):p.expired?'Renew topics to enable alerts.':button('watch','Enable alerts','','primary')}`:''}
    </article><div>
    ${controlPanel()}
    ${alerts.length?`<h2>New matches · ${home.unread}</h2>${alerts.map(matchCard).join('')}
    ${home.unread>5?'<p>Mark posts seen to reveal earlier alerts.</p>':''}`:''}
    ${twin.model_available?`<article><h2>${tr('Explore related topics')}</h2>
      <p><small>Compare saved topics with up to 64 recent post titles using the server’s Ollama model. Suggestions may be imperfect.</small></p>
      ${button('related','Find related topics','','primary')}
      <p role="status" id="searchStatus">${twin.model_error?'Model unavailable. Regular matches are still available.':
        twin.related?.length===0?'No additional suggestions found.':''}</p></article>
      ${(twin.related || []).map(matchCard).join('')}`:''}
    <h2>${tr('People to meet')}</h2>
      ${suggestions.map(matchCard).join('') || `<article>${alerts.length?'No additional suggestions.':tr(empty)}</article>`}
      <small>Up to five people from recent posts. Matches include keywords and common alternative names. Only a request you send will appear in someone else’s inbox.</small>
    </div></div>`
}

function matchCard(m) {
  return `<article>
        <span class="tag">${esc(m.kind)} · ${esc(m.title)}</span>
        <p class="body"><strong>@${esc(m.author)} · ${esc(m.topic)}</strong></p>
        <p class="body">${esc(m.body)}</p>
        ${m.semantic?'<p class="tag">Possible match · Model suggestion</p>':''}
        <p><small>${m.kind==='Event'?'Event matching your interests':m.kind==='Offer'?'Matches what you need':'Matches what you offer'} · ${esc(m.reasons.join(', '))}</small></p>
        ${(m.aliases || []).map(a=>`<p><small>“${esc(a.found)}” is another name for “${esc(a.term)}”</small></p>`).join('')}
        <div class="row">${m.kind==='Event'?button('viewEvent','View event',m.id,'primary'):button('introduce','Request introduction',m.id,'primary')}${m.unread?button('seen','Mark seen',m.id):''}${button('hide','Hide post',m.id)}</div>
      </article>`
}

function inbox() {
  const partner = i=>esc(i.author===home.name?i.guest:i.author)
  const current = home.intros.find(i=>i.id===thread)
  const group = home.circles.find(c=>'g.'+c.id===thread)
  return `<div class="grid inbox"><div>
    <article><h2>Circle chats</h2><div class="row">${home.circles.map(c=>button('chat',c.title+(c.in_call?' · Call active':''),'g.'+c.id,group===c?'active':'')).join('')}</div>
    <small>All circle members can read the group history, including future members.</small></article>
    <details><summary>Private notifications</summary><p>Alerts say “New activity” or “Incoming call” without names or content.</p>
    <button id="pushOn">Enable notifications</button> <button id="pushOff">Turn off</button></details>
    <h2>${tr('Introductions')}</h2>
    ${home.intros.map(i=>`<article><strong>@${partner(i)} · ${esc(i.topic)}</strong>
      <p><small>${esc(home.circles.find(c=>c.id===i.circle)?.title)}</small></p>
      <div class="row">${i.state==='accepted'?button('chat',i.ringing?'Incoming call · Open chat':'Open chat',i.id,'primary'):
        i.author===home.name?button('accept','Accept',i.id,'primary')+button('decline','Decline',i.id):'Waiting for approval'}</div></article>`).join('') || '<p>No introductions yet. Request one from a circle post.</p>'}</div>
    ${current||group?`<article id="conversation"><h2>${group?esc(group.title):'@'+partner(current)}</h2>
      <small id="connection" role="status">Connecting…</small>
      ${group?'<p>Join a circle call · up to four people. Anyone in this circle can join and receive your media.</p>':''}<div class="row"><button id="voiceCall">${group?'Join with audio':'Audio call'}</button><button id="videoCall">${group?'Join with video':'Video call'}</button><button hidden id="answer">Answer</button><button hidden id="hang">End call</button></div>
      <div class="row"><button hidden id="muteMic">Mute microphone</button><button hidden id="muteCamera">Turn camera off</button></div>
      <div id="participants"></div>
      <p id="calling" role="status"></p><video hidden autoplay playsinline id="remote"></video><video hidden muted autoplay playsinline id="local"></video>
      <details><summary>Private text · experimental</summary>
      <p>Create a shared recovery key, send it separately through a trusted channel and compare fingerprints with everyone in this chat. Use a new key after membership changes. Anyone with this key can read protected messages. ${home.private_files?'Files are encrypted locally and cannot be scanned by the server. Only download trusted files.':'Protected attachments are unavailable on this server.'} Keep a safe copy. The server cannot recover it.</p>
      <button id="generateKey">Create key</button><label>Recovery key<input type="password" autocomplete="off" id="secret"></label>
      <button id="unlock">Unlock text</button> <button id="lock">Lock</button>
      <p id="fingerprint"></p></details>
      <p id="privacy">Standard messages are readable by the server.</p>
      <div class="row"><button id="older" hidden>Earlier messages</button><input type="search" id="findText" aria-label="Search loaded messages" placeholder="Search loaded messages"></div>
      <small id="found" role="status"></small>
      <div id="thread" role="log" aria-label="Messages">${messages.map(m=>`<p class="${m.author===home.name?'mine':''}"><b>@${esc(m.author)}</b> ${esc(m.body)}</p>`).join('')}</div>
      <small id="presence" role="status"></small>
      <form id="message"><label>${tr('Message')}<textarea name="body" maxlength="1200"></textarea></label>
      <div class="row"><button class="primary">${tr('Send')}</button><button type="button" id="record">Record voice</button></div>
      <label>Photo, video, audio, PDF or text · 2 MiB<input type="file" id="file" data-private="${!!home.private_files}" accept="image/jpeg,image/png,audio/webm,audio/ogg,audio/mp4,video/mp4,video/webm,application/pdf,text/plain"></label>
      <div class="row"><small id="recorded"></small><button type="button" hidden id="discardVoice">Discard voice note</button></div>
      <audio controls hidden id="preview"></audio></form>
      <label><input type="checkbox" id="receipts"> Share read receipts for this visit</label>
      <details><summary>On-device help</summary><p>Uses recent visible text and an available browser model on this device. Falls back to excerpts and suggested phrases. Review before sending.</p>
      <button id="actions">Questions and plans</button> <button id="recap">Summarize</button> <button id="suggest">Suggest a reply</button><p id="summary"></p></details>
      <p id="chatError" role="alert"></p>
    </article>`:'<article>Choose a conversation to start.</article>'}</div>`
}
async function submit(form) {
  const entries = [...new FormData(form)]
  const data = Object.fromEntries(entries)
  if(form.id==='profile'){
    for(const slot of ['avatar','cover']){
      if(data['remove_'+slot])data[slot]=''
      else if(data[slot]?.size)data[slot]=await upload(data[slot])
      else delete data[slot]
      delete data['remove_'+slot]
    }
  }
  if(['Story','Event','compose'].includes(form.id)){
    if(data.photo?.size){
      if(!data.alt?.trim())throw Error('Describe the attached image for screen readers.')
      data.photo=await upload(data.photo)
    }else{delete data.photo;delete data.alt}
  }
  if(form.dataset?.growth){
    const result=await growth.submit(form,data)
    if(result==='stay')return
    if(result==='resume'){render();$('resumeView').focus();return}
    return refresh()
  }
  if(form.id==='studioBrief'){
    const result=await saveBrief(form,data)
    await refresh()
    $('project-'+result.id)?.focus()
    return
  }
  if(form.dataset?.rules){
    await api('circles/'+form.dataset.rules+'/settings',{locked:!!data.locked,guidelines:data.guidelines},'PUT')
    return refresh()
  }
  if(form.dataset?.project){
    const due=data.due?new Date(data.due).getTime()/1000:null
    if(due && (due<=Date.now()/1000||due>Date.now()/1000+2592000))throw Error('Choose a future time in the next 30 days.')
    if(data.due&&!Number.isFinite(due))throw Error('Choose a valid time.')
    await api('studio/'+form.dataset.project+'/review',{approve:!!data.approve,story:!!data.story,due,previous_due:Number(form.dataset.due)||null})
    return refresh()
  }
  if(form.dataset?.post){
    await api('social/'+form.dataset.post+'/'+form.dataset.op,data.value,'POST')
    return refresh()
  }
  switch(form.id){
    case 'examples':
      await api('intelligence/style',{consent:!!data.consent,samples:data.samples.split('\n').map(s=>s.trim()).filter(Boolean)})
      break
    case 'formats':
      await api('intelligence/formats',{choices:entries.filter(([name])=>name==='choice').map(([,v])=>v)},'PUT')
      break
    case 'plan':{
      const recipient=form.elements.intro.selectedOptions[0].textContent
      if(!confirm([recipient,'Send when the worker runs',data.first.trim(),'If quiet for '+data.wait+' minutes',data.followup.trim(),'Approve both messages?'].join('\n')))return
      await api('intelligence/plan',{...data,approve:true,wait:Number(data.wait)})
      break
    }
    case 'grant':{
      if(data.context&&!data.phrase.trim())throw Error('Enter the question to match.')
      const mode=data.context?'context':data.phrase.trim()?'reply':'once'
      delete data.context
      const recipient=form.elements.intro.selectedOptions[0].textContent
      const scope=mode==='once'?'Send once after '+data.delay+' min':'Reply up to '+data.limit+' times to “'+data.phrase.trim()+'”'
      if(!confirm([recipient,mode==='context'?scope+' (latest only, case and spacing ignored)':scope,'Expires in '+data.minutes+' min','Send this exact text?',data.reply.trim()].join('\n')))return
      await api('intelligence/grants',{...data,mode,approve:true,limit:+data.limit,delay:+data.delay,minutes:+data.minutes})
      break
    }
    case 'publishNote':await api('explore',{body:data.body,publish:!!data.publish});notePages=[];searchMembers='';memberPage=0;break
    case 'curation':{
      const tags=v=>v.split(',').map(x=>x.trim()).filter(Boolean)
      await api('feed/preferences',{interests:tags(data.interests),muted:tags(data.muted)},'PUT')
      batches=[];screenIndex=feedPage=0;break
    }
    case 'memberSearch':notePages=[];searchMembers=data.q;memberPage=0;break
    case 'directory':await api('directory',{...data,listed:!!data.listed},'PUT');break
    case 'profile':await api('profile',data,'PUT');break
    case 'search':batches=[];screenIndex=feedPage=0;q=data.q;feedScope=data.scope;feedDays=Number(data.days);break
    case 'Event':case 'Story':{
      const {cid,title,body,starts}=data
      await api('moments/'+cid,{title,body,kind:form.id,photo:data.photo,alt:data.alt,starts:starts?new Date(starts).getTime()/1000:null})
      resetFeed();mode='latest'
      break
    }
    case 'register': case 'login':
      await api('auth/'+form.id,data)
      tab='Canvas'
      break
    case 'join':
      data.code=data.code.trim().split('#invite=').pop()
      circle=await api('join',data)
      code=''; tab='Canvas'
      break
    case 'create':
      circle=await api('circles',data)
      code=''; tab='Canvas'
      break
    case 'preferences': {
      const split = raw => raw.split(',').map(x=>x.trim()).filter(Boolean)
      const seeking = split(data.seeking), offering = split(data.offering)
      if (!seeking.length && !offering.length) throw Error('Enter at least one topic.')
      if ([seeking, offering].some(xs=>xs.length>8 || xs.some(x=>x.length>42)))
        throw Error('Use up to eight topics per field, each up to 42 characters.')
      await api('twin',{seeking,offering,scope:data.scope || null},'PUT')
      break
    }
    case 'card':
      data.scope=data.scope || null
      data.days=Number(data.days)
      if(editing) await api('memory/'+editing,data,'PUT')
      else await api('memory',data)
      editing=null
      break
    case 'tone':
      await api('memory/settings',{tone:data.tone,paused:!!data.paused},'PUT')
      break
    case 'compose': {
      data.memory_ids=entries.filter(([k])=>k==='memory').map(([,v])=>v)
      data.ground=!!data.ground
      delete data.memory
      if(data.memory_ids.length>3) throw Error('Choose up to three memories.')
      if(data.memory_ids.length && !data.assist) throw Error('Check Twin assistance to include selected memories.')
      const d=await api('circles/'+circle.id+'/drafts',{...data,assist:!!data.assist})
      dialog.innerHTML=`<h2 id="title">Review for ${esc(circle.title)}</h2>
        <small>${d.engine} · ${esc(data.topic)} · ${data.kind}</small>
        ${data.assist?`<p><small>Tone · ${esc(d.tone)}</small></p>`:''}
        ${d.sources.length?`<p class="alert">This post shares saved details · ${esc(d.sources.join(', '))}</p>`:''}
        <p class="body">${esc(d.body)}</p>${data.photo?`<p>Photo · ${esc(data.alt)}</p>`:''}<p>Visible to current and future circle members after approval.</p>
        <div class="row">${button('approve','Approve & publish',d.id,'primary')}${button('discard','Discard & revise',d.id)}</div>
        <p id="dialogError" role="alert"></p>`
      dialog.showModal()
      return
    }
    case 'message': if(globalThis.liveChat)return globalThis.liveChat.send(); await api('chat/'+thread,data); form.reset(); break
  }
  await refresh()
}
async function act(action,id) {
  if(globalThis.twinPreview){
    if(action==='resetPreview')return location.replace('./')
    if(['bindEmail','verifyEmail','report','directoryReport','noteReport','block','deleteAccount','activate'].includes(action))twinPreview.requiresServer()
  }
  switch(action){
    case 'modelNotes':case 'extract':{
      const normalize=s=>s.normalize('NFKC').toLowerCase().trim().replace(/\s+/g,' ')
      const seen=new Set(journal.cards.map(c=>normalize(c.detail)))
      const choices=$('suggestions')
      choices.replaceChildren()
      const input=$('notes').value
      const useModel=action==='modelNotes'
      const lines=input.split(useModel?/[\r\n]+/u:/(?:[\r\n]+|[.!?।]+(?=\s|$))/u).map(line=>line.trim()).filter(Boolean)
      const labels=new Map()
      if(useModel){
        if(!lines.length||lines.length>8||lines.some(line=>line.length>180))throw Error('Enter 1–8 lines of up to 180 characters.')
        if(!confirm('Send these '+lines.length+' lines for local AI classification? Avoid sensitive details. Nothing will be saved automatically.'))return
        const results=await api('intelligence/notes',{consent:true,lines})
        if(input!==$('notes').value)throw Error('Notes changed. Try again.')
        for(const r of results)labels.set(r.index,r.kind)
      }
      for(const [i,line] of lines.entries()){
        const detail=line.trim()
        if(!detail||detail.length>180||seen.has(normalize(detail)))continue
        const kind=useModel?labels.get(i):/\b(?:goals?|want to|plan to|aim to)\b|ಲಕ್ಷ್ಯ|ಗುರಿ|लक्ष्य|चाहता हूँ|चाहती हूँ/i.test(detail)?'Goal':
          /\b(?:projects?|building|built|developed)\b|ಯೋಜನೆ|ನಿರ್ಮಿಸಿದ|परियोजना|प्रोजेक्ट/i.test(detail)?'Project':
          /\b(?:skills?|know|proficient|experienced in)\b|ಕೌಶಲ|ಬಲ್ಲೆ|कौशल|सीखा/i.test(detail)?'Skill':null
        if(!kind)continue
        seen.add(normalize(detail))
        const b=document.createElement('button')
        b.type='button'
        b.textContent=kind+' · '+detail
        b.onclick=()=>{
          const fields=$('card').elements
          fields.kind.value=kind
          fields.detail.value=detail
          fields.detail.focus()
        }
        choices.append(b)
        if(choices.childElementCount===12)break
      }
      if(!choices.childElementCount)choices.textContent='No new goals, projects or skills found.'
      return
    }
    case 'growth':{
      const result=await growth.act(id)
      if(result==='stay')return
      if(result==='resume'){render();$('resumeView').focus();return}
      break
    }
    case 'previousSlide':case 'nextSlide':{
      const group=$(id)
      const slides=[...group.querySelectorAll('figure')]
      const index=(slides.findIndex(f=>!f.hidden)+(action==='nextSlide'?1:-1)+slides.length)%slides.length
      slides.forEach((f,i)=>f.hidden=i!==index)
      group.querySelector('span').textContent=(index+1)+' / '+slides.length
      return
    }
    case 'jumpStudio':$('project-'+id)?.focus();return
    case 'planStudio':{
      const form=$('studioBrief'),fields=form.elements,idea=fields.brief.value
      if(!idea.trim())throw Error('Write a short idea first.')
      const plan=await api('studio/plan',{idea,ai:id==='ai'})
      if(!form.isConnected||fields.brief.value!==idea)return
      const refreshPlan=()=>{
        const seconds=Number(fields.pace.value)
        const lines=fields.brief.value.split('\n').filter(l=>l.trim())
        const panel=$('scenePlan')
        const files=fields.source.files
        const secondsTotal=Math.max(lines.length,files.length)*seconds
        panel.innerHTML=`<small>${esc(plan.engine)} · ${secondsTotal}s of scenes · ${secondsTotal>15?'shorten to 15 seconds':'review before saving'}</small>`
        lines.slice(0,5).forEach((line,i)=>{
          const row=document.createElement('div'),move=document.createElement('button')
          row.textContent=`${i*seconds}s · ${line} `
          if(i){
            move.type='button';move.textContent='Move up'
            move.onclick=()=>{
              const scene=lines.splice(i,1)[0]
              lines.splice(i-1,0,scene)
              fields.brief.value=lines.join('\n')
              refreshPlan()
            }
            row.append(move)
          }
          panel.append(row)
        })
      }
      fields.kind.value='Reel'
      fields.brief.value=plan.lines.join('\n')
      fields.pace.value='3'
      fields.motion.value=fields.source.files[0]?.type.startsWith('video/')||['video','video_edit'].includes(fields.generation?.value)?'Still':'Zoom'
      fields.captions.checked=true
      fields.brief.oninput=fields.pace.onchange=refreshPlan
      fields.source.onchange=()=>{
        if(fields.source.files[0]?.type.startsWith('video/'))fields.motion.value='Still'
        refreshPlan()
      }
      if(fields.generation)fields.generation.onchange=()=>{
        if(['video','video_edit'].includes(fields.generation.value))fields.motion.value='Still'
      }
      refreshPlan()
      return
    }
    case 'renderStudio':case 'queueStudio':
      $('notice').textContent='Preparing your preview…'
      let rendered
      try{rendered=await api('studio/'+id+'/render'+(action==='queueStudio'?'?queue=true':''),{})}
      finally{$('notice').textContent=''}
      await refresh()
      if(rendered?.queued)$('notice').textContent='Preview queued. Refresh Studio to check progress.'
      $('project-'+id)?.focus();return
    case 'cancelStudio':await api('studio/'+id+'/review',{approve:false,previous_due:workspace.projects.find(p=>p.id===id).due});break
    case 'releaseStudio':await api('studio/'+id+'/release',await proof());break
    case 'withdrawStudio':
      if(!confirm('Remove the project, its schedule and any published post?'))return
      await api('studio/'+id,undefined,'DELETE');break
    case 'viewStudio':resetFeed();pid=id;tab='Feed';break
    case 'recall':{
      const fields=$('compose').elements
      const query=[fields.topic.value,fields.body.value].join(' ').trim()
      if(!query)throw Error('Enter a topic or message to compare.')
      if(!confirm('Compare this draft with up to 80 of your published requests, offers and updates in this circle? No model call or memory is created.'))return
      const results=await api('intelligence/recall/'+circle.id,{query,consent:true})
      $('earlier').innerHTML=results.map(p=>`<details><summary>${esc(p.topic)} · ${when(p.published)}</summary>
        <p class="body">${esc(p.body)}</p></details>`).join('')||'No related posts in this circle.'
      return
    }
    case 'overlap':{
      const pairs=await api('intelligence/overlaps')
      const items=new Map(journal.cards.map(c=>[c.id,c]))
      $('overlaps').innerHTML=pairs.filter(p=>items.has(p.a)&&items.has(p.b)).map(p=>
        `<section><small>Similar wording · review differences before editing</small>${[p.a,p.b].map(k=>
          `<p>${esc(items.get(k).detail)} ${button('editCard','Edit',k)}</p>`).join('')}</section>`).join('')||'No close matches in the same category and circle.'
      return
    }
    case 'consolidate':{
      const copies=duplicateCards()
      const list=copies.map(c=>c.kind+' · '+c.detail+' · Linked drafts '+c.pending).join('\n')
      if(!confirm('Remove these duplicates? The earliest expiry stays in each circle and category. Linked pending drafts will be deleted.\n'+list))return
      const result=await api('memory-tools/consolidate',{ids:copies.map(c=>c.id)})
      $('notice').textContent='Duplicate memories removed · '+result.removed
      break
    }
    case 'semantic':case 'retrieve':{
      const fields=$('compose').elements
      const query=[fields.topic.value,fields.body.value].join(' ').trim()
      if(!query)throw Error('Enter a topic or draft first.')
      const semantic=action==='semantic'
      if(semantic&&!confirm('Send the current draft and eligible memories for this circle to the configured local embedding model? Vectors stay with saved memories until they expire or are deleted.'))return
      const found=await api('intelligence/search/'+circle.id,{query,semantic})
      $('retrieved').innerHTML=found.length?'<small>Review these before including them.</small>'+found.map(m=>`<p>${esc(m.detail)} ${button('include','Include',m.id)}</p>`).join(''):'No matching memories.'
      return
    }
    case 'include':{
      const field=Array.from(document.querySelectorAll('#compose [name=memory]')).find(x=>x.value===id)
      if(!field)throw Error('Refresh the canvas.')
      field.checked=true
      field.closest('details').open=true
      $('compose').elements.assist.checked=true
      return
    }
    case 'rankRoles':{
      const roles=await api('intelligence/opportunities',{})
      $('rankedRoles').innerHTML=roles.map(r=>`<p><a target="_blank" rel="noopener noreferrer" href="${esc(r.link)}">${esc(r.title)}</a> · ${esc(r.company)}<br><small>Matched ${esc(r.reasons.join(', '))}</small></p>`).join('')||'No current matches.'
      return
    }
    case 'exchange':{
      const pair=twin.intelligence.exchanges.find(x=>x.intro===id)
      const form=$('plan')
      if(!pair||!form)throw Error('Refresh your matches.')
      const fields=form.elements
      if((fields.first.value||fields.followup.value)&&!confirm('Replace the unsent plan?'))return
      fields.intro.value=id
      fields.first.value='Could we exchange feedback? I can help with '+pair.give[0]+' and would like help with '+pair.receive[0]+'.'
      fields.followup.value=pair.format?'Would this format work for you? '+pair.format:'Would a short conversation this week work for you?'
      form.closest('details').open=true
      fields.first.focus()
      return
    }
    case 'option':await api('intelligence/options/'+id,{});break
    case 'stopGrant':await api('intelligence/grants/'+id,undefined,'DELETE');break
    case 'runGrant':await api('intelligence/run',{});break
    case 'viewEvent':resetFeed();pid=id;tab='Feed';break
    case 'loginProvider':case 'linkProvider':
      return startProvider(action==='loginProvider'?'login':'link',id)
    case 'keyLogin':await passkey(false);tab='Canvas';break
    case 'passkey':await passkey(true);break
    case 'sendReset':{
      const name=prompt('Account handle')
      if(!name)return
      await api('mail/request',{name})
      $('notice').textContent='If eligible, a code will be emailed. It expires after 15 minutes.'
      return
    }
    case 'finishReset':{
      const name=prompt('Account handle')
      if(!name)return
      const token=await askSecret('Email reset code','off')
      if(!token)return
      const password=await askSecret('New password, at least 12 characters','new-password')
      if(!password)return
      await api('mail/reset',{name,token,password,code:prompt('Authenticator code if enabled')||''})
      alert('Password reset. Sign in again and re-link passkeys and external providers.')
      return login()
    }
    case 'bindEmail':{
      const address=prompt('Address for password recovery')
      if(!address)return
      await api('mail/bind',{address,...await proof()})
      $('notice').textContent='Use Verify address with the code sent to your inbox within 15 minutes.'
      return
    }
    case 'verifyEmail':{
      const token=await askSecret('Email verification code','off')
      if(!token)return
      await api('mail/verify',token,'POST')
      break
    }
    case 'removeEmail':await api('mail/remove',await proof());break
    case 'recover': {
      const name=prompt('Handle')
      const recovery=await askSecret('Single-use recovery code','off')
      const password=await askSecret('New password, at least 12 characters','new-password')
      if(!name||!recovery||!password)return
      await api('recover',{name,recovery,password})
      alert('Password reset. Sign in again and re-enroll your sign-in methods.')
      return login()
    }
    case 'tip':{
      const plan=await api('trial')
      if(plan.owner!==home.name)throw Error('Sign in again.')
      if(plan.spent+5>plan.ceiling)throw Error('Set a test cap in Pocket first.')
      if(!confirm('Add ₹5 simulated credit to this creator once for this post? No money moves.'))return
      await api('trial',{revision:plan.revision,action:'tip',post:id})
      $('notice').textContent='Test credit recorded.'
      return
    }
    case 'setRestriction':{
      const disabled=!safety.restricted.includes(id)
      if(disabled&&['automation','models'].includes(id)&&!confirm(id==='automation'?
          'Stop daily briefs and revoke all automated replies and queued follow-ups?':'Stop new model requests and cancel pending AI renders?'))return
      await api('privacy/'+id,{disabled},'PUT')
      break
    }
    case 'revokeOthers':{
      const result=await api('security/revoke-others',await proof())
      $('notice').textContent='Other sessions signed out · '+result.revoked
      break
    }
    case 'revoke':await api('devices/'+id,undefined,'DELETE');break
    case 'unlink':await api('credentials/'+encodeURIComponent(id),undefined,'DELETE');break
    case 'evict': {
      const name=prompt('Handle to remove. Their posts and associated chats in this circle will be deleted.')
      if(!name||!confirm('Remove @'+name+' and rotate the invite?'))return
      await api('circles/'+id+'/members/'+encodeURIComponent(name),undefined,'DELETE')
      break
    }
    case 'block':case 'unblock':case 'report':case 'appeal':case 'hideReport':case 'restoreReport':case 'dismiss':case 'uphold':{
      if(action==='block'&&!confirm('Block @'+id+' and close all mutual chats?'))return
      const needsReason=['hideReport','uphold'].includes(action)
      const detail=needsReason?$('reason-'+id).value:['report','appeal'].includes(action)?prompt('Reason for review by a moderator'):''
      if(needsReason&&!detail)throw Error('Select the policy reason for this decision.')
      if(detail===null)return
      const result=await api('safety/'+action.replace('Report','')+'/'+id,detail,'POST')
      if(action==='report')alert('Case '+result.case.slice(0,8)+'. Track it in Safety under My reports.')
      break
    }
    case 'setup':case 'activate':case 'export':case 'deleteAccount':case 'remove-factor':{
      if(action==='deleteAccount'&&prompt('Type your handle to permanently delete your account')!==home.name)return
      const data=await api('security/'+(action==='deleteAccount'?'delete':action),await proof())
      if(action==='deleteAccount')return login()
      if(data.secret)alert('Add this key to your authenticator, then choose Confirm code. '+data.secret)
      if(data.recovery)alert('Save this single-use recovery code offline. '+data.recovery)
      if(action==='export'){
        const link=document.createElement('a')
        link.href=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}))
        link.download='twinstagram-account.json'
        link.click()
        setTimeout(()=>URL.revokeObjectURL(link.href),1000)
      }
      break
    }
    case 'signup':return login(true)
    case 'signin':return login()
    case 'mode':resetFeed();mode=id;break
    case 'memberPage':memberPage=Number(id);break
    case 'screen':return selectItem(Number(id))
    case 'nextBatch':batches.push(socialData.cursor);screenIndex=feedPage=0;break
    case 'backBatch':batches.pop();screenIndex=feedPage=0;break
    case 'olderNotes':notePages.push(board.cursor);break
    case 'backNotes':notePages.pop();break
    case 'removeNote':if(!confirm('Delete this member update?'))return;await api('explore/'+id,undefined,'DELETE');break
    case 'pin':case 'unpin':case 'undo':case 'repost':await api('feed/'+id+'/'+action,{});break
    case 'unlist':if(!confirm('Remove your introduction and delete all your member updates?'))return;await api('directory',{listed:false,headline:'',bio:''},'PUT');break
    case 'noteReport':case 'directoryReport':{
      const reason=prompt('Why are you reporting this content?')
      if(!reason?.trim())return
      await api('support',{category:'Problem',body:((action==='noteReport'?'Member update ':'Introduction @')+id+' · '+reason).slice(0,1000)})
      $('notice').textContent='Report sent to moderators.'
      return
    }
    case 'feedPage':screenIndex=0;feedPage=Number(id);break
    case 'resetSearch':resetFeed();break
    case 'tag':batches=[];screenIndex=feedPage=0;q=id;break
    case 'folder':batches=[];screenIndex=feedPage=0;folder=id;break
    case 'follow':case 'unfollow':case 'request':case 'remove':case 'friend':
      await api('network/'+id+'/'+(action==='friend'?'accept':action),{});break
    case 'olderComments':{
      const post=socialData.posts.find(p=>p.id===id)
      const last=post.comments.at(-1)
      const page=await api('social/'+id+'/comments?'+new URLSearchParams({before:last.created,anchor:last.id}))
      const target=$('comments-'+id)
      if(!target)return
      post.comments.push(...page.items)
      target.insertAdjacentHTML('beforeend',commentRows(page.items,post.author===home.name))
      if(!page.more)target.nextElementSibling.remove()
      return
    }
    case 'eraseComment':await api('comments/'+id,undefined,'DELETE');break
    case 'share':{
      const link=location.origin+location.pathname+'#post='+id
      try{await navigator.clipboard.writeText(link);$('notice').textContent=tr('Link copied')}
      catch{prompt(tr('Copy link'),link)}
      return
    }
    case 'unsave':case 'react':case 'rsvp':{
      const [post,reaction]=id.split(':')
      const item=socialData.posts.find(p=>p.id===post)
      const value=action==='rsvp'?(item.going?'no':'yes'):reaction===item.mine?'':reaction||''
      await api('social/'+post+'/'+(action==='unsave'?'save':action),value,'POST')
      break
    }
    case 'logout':resetFeed();mode='personal';socialData=null;await api('logout',{}); code=''; return login()
    case 'open':circle={id};tab='Canvas';break
    case 'reviewBrief':return act('tab','Memory')
    case 'jumpTo':$('jump').close();return act('tab',id)
    case 'tab':resetFeed();tab=id;thread=null;editing=null;break
    case 'editCard':editing=id;render();$('card').scrollIntoView({block:'nearest'});return
    case 'cancelEdit':editing=null;render();return
    case 'forgetSelected':{
      const ids=[...document.querySelectorAll('[data-card-index]:not([hidden]) .forgetChoice:checked')].map(el=>el.value)
      if(!ids.length)throw Error('Select at least one detail for removal.')
      if(!confirm('Forget '+ids.length+' selected details and remove linked pending drafts? Published posts stay.'))return
      await api('memory-tools/forget',{ids});break
    }
    case 'briefStart':
      if(!confirm('Allow daily local matching using this memory and the selected circle for up to seven days?'))return
      await api('brief',{card:id,circle:$('room-'+id).value,kind:$('kind-'+id).value,consent:true})
      break
    case 'resetBrief':
      if(!confirm('Clear ratings and hidden suggestions? Your memory and daily schedule will stay active.'))return
      await api('brief/reset',{revision:journal.brief.revision})
      break
    case 'briefStop':
      if(!confirm('Stop the brief and delete its ratings?'))return
      await api('brief',undefined,'DELETE')
      break
    case 'briefNow':
      await api('brief/refresh',{revision:journal.brief.revision})
      break
    case 'briefModel':
      if(!confirm('Use one model reservation to compare this memory with up to 40 circle topics on local Ollama? Future daily runs stay local without a model.'))return
      await api('brief/semantic',{revision:journal.brief.revision,consent:true})
      break
    case 'briefUp':
    case 'briefDown':
      await api('brief/rate',{revision:journal.brief.revision,post:id,helpful:action==='briefUp'})
      break
    case 'renewCard':
      if(!confirm('Keep this detail until 30 days from today? Its audience stays the same.'))return
      await api('memory-tools/renew/'+id,{});break
    case 'forgetCard':
      if(!confirm('Forget this memory and remove pending drafts using it?')) return
      await api('memory/'+id,undefined,'DELETE');break
    case 'clearCards':
      if(!confirm('Clear all memories, learned tone, preferences, activity and linked pending drafts? Published posts will stay.'))return
      await api('memory',undefined,'DELETE');editing=null;break
    case 'chat':thread=id;break
    case 'rotate':
      if (!confirm('Invalidate the old invitation for this circle?')) return
      await api('circles/'+id+'/rotate',{});break
    case 'related': {
      const form = $('preferences')
      if (Array.from(form.elements).some(el=>el.tagName==='INPUT' && el.value!==el.defaultValue)
          || form.elements.scope.value!==(twin.profile.scope || '')) {
        throw Error('Save your edited topics before searching.')
      }
      $('searchStatus').textContent='Comparing topics…'
      try {
        twin={...await api('twin/related/search',{}),intelligence:twin.intelligence,brief:twin.brief}
        render()
      } finally {
        if ($('searchStatus')?.textContent==='Comparing topics…') $('searchStatus').textContent=''
      }
      return
    }
    case 'seen':await api('twin/seen/'+id,{});break
    case 'watch':case 'stop':
    case 'pause':case 'resume':case 'restore':await api('twin/'+action,{});break
    case 'forget':
      if(!confirm('Remove your private topics and hidden suggestions? Posts and introductions stay unchanged.'))return
      await api('twin',undefined,'DELETE');break
    case 'hide':await api('twin/hide/'+id,{});break
    case 'introduce':await api('posts/'+id+'/connect',{});thread=null;tab='Inbox';break
    case 'connect':await api('posts/'+id+'/connect',{});break
    case 'accept':case 'decline':await api('intros/'+id+'/'+action,{});break
    case 'approve':await api('posts/'+id+'/approve',{});dialog.close();break
    case 'discard':
      try {await api('posts/'+id,undefined,'DELETE')}
      finally {dialog.close();dialog.innerHTML=''}
      return
    case 'delete':
      if (!confirm('Delete the post and all conversations tied to it?')) return
      await api('posts/'+id,undefined,'DELETE');break
  }
  await refresh()
}
async function run(fn){
  if(busy)return
  busy=true
  $('notice').textContent=''
  $('error').textContent=''
  const buttons=document.querySelectorAll('button:enabled,#select:enabled,#lang:enabled')
  app.setAttribute?.('aria-busy','true')
  buttons.forEach(b=>b.disabled=true)
  try{await fn()}catch(e){
    const target=dialog.open?$('dialogError'):$('error')
    target.textContent=e.message
    target.scrollIntoView({block:'nearest'})
  }finally{busy=false;app.removeAttribute?.('aria-busy');buttons.forEach(b=>b.disabled=false)}
}
document.addEventListener('click',e=>{
  const b=e.target.closest('[data-action]')
  if(b)run(async()=>{
    const {action,id}=b.dataset
    await act(action,id)
    if(!b.isConnected && document.activeElement===document.body){
      const next=[...document.querySelectorAll('[data-action]')].find(el=>el.dataset.action===action && el.dataset.id===id && el.getClientRects().length)
      ;(next||app).focus({preventScroll:true})
    }
  })
})
document.addEventListener('submit',e=>{e.preventDefault();run(()=>submit(e.target))})
document.addEventListener('change',e=>{if(e.target.id==='select')run(()=>act('open',e.target.value))})
dialog.addEventListener('cancel',e=>{e.preventDefault();dialog.querySelector('[data-action="discard"]').click()})
function providerButtons(mode){
  return providers.map(p=>button(mode+'Provider',(mode==='login'?'Sign in with ':'Link ')+(p==='google'?'Google':'Apple'),p)).join('')
}
async function startProvider(mode,provider){
  const base=mode+'/'+provider+'/'
  const {client,nonce}=await api(base+'begin',mode==='link'?await proof():{})
  const state=crypto.randomUUID()
  const verifier=crypto.randomUUID()+crypto.randomUUID()
  sessionStorage.setItem('oauth',JSON.stringify({state,verifier,mode,provider}))
  const params=new URLSearchParams({state,nonce,redirect_uri:location.origin+'/',response_type:'code',client_id:client})
  const google=provider==='google'
  if(google){
    const hash=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(verifier))
    params.set('code_challenge',btoa(String.fromCharCode(...new Uint8Array(hash))).replaceAll('+','-').replaceAll('/','_').replaceAll('=',''))
    params.set('code_challenge_method','S256')
    params.set('scope','openid')
  }
  const url=google?'https://accounts.google.com/o/oauth2/v2/auth':'https://appleid.apple.com/auth/authorize'
  location.assign(url+'?'+params)
}
run(async()=>{
  ;[providers,registration]=await Promise.all([api('providers'),api('registration')])
  const target=new URLSearchParams(location.hash.slice(1)).get('view')
  if(Object.hasOwn(icons,target)&&!invite&&!pid){
    tab=target
    history.replaceState(null,'',location.pathname+location.search)
  }
  const query=new URLSearchParams(location.search)
  if(query.has('state')){
    history.replaceState(null,'',location.pathname)
    const saved=JSON.parse(sessionStorage.getItem('oauth')||'null')
    sessionStorage.removeItem('oauth')
    login()
    if(!saved||saved.state!==query.get('state')||!query.get('code'))throw Error('Sign-in cancelled or expired.')
    const code=saved.mode==='login'?prompt('Authenticator code if enabled, otherwise leave blank')||'':''
    await api(saved.mode+'/'+saved.provider+'/finish',{authorization:query.get('code'),verifier:saved.verifier,code})
    tab=saved.mode==='link'?'Safety':'Canvas'
  }
  try{await refresh()}catch(e){if(e.message!=='Please sign in')throw e}
})
