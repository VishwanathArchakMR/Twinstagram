// Read only appearance preferences. No user-specific content is cached.
const systemTheme=matchMedia('(prefers-color-scheme:dark)')
function appearance(){
  let choice
  try{choice=localStorage.getItem('theme')}catch{}
  document.documentElement.dataset.theme=['dark','light'].includes(choice)?choice:systemTheme.matches?'dark':'light'
}
appearance()
systemTheme.addEventListener('change',appearance)
window.addEventListener('storage',e=>{if(!e.key||e.key==='theme')appearance()})
