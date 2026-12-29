const assert=require('node:assert/strict')
const {origin}=require('./origin')
const config=require('./app.json').expo
const build=require('./app.config')
assert.equal(origin('https://BETA.example.org:443/'),'https://beta.example.org')
assert.equal(origin('https://demo.example.org:8443'),'https://demo.example.org:8443')
for(const bad of ['http://example.org','https://example.org/a','https://user@example.org',
    'https://.site.org','https://site.org?code','https://example.org:99999','https://demo..org','https://site.org#token']){
  assert.equal(origin(bad),'')
}
delete process.env.EXPO_PUBLIC_TWIN_ORIGIN
delete process.env.EXPO_PUBLIC_TWIN_PREVIEW
process.env.TWIN_STORE_BUILD='1'
assert.throws(()=>build({config}))
process.env.EXPO_PUBLIC_TWIN_ORIGIN='https://beta.example.org'
assert.equal(build({config}).android.package,config.android.package)
process.env.EXPO_PUBLIC_TWIN_PREVIEW='1'
assert.throws(()=>build({config}))
delete process.env.TWIN_STORE_BUILD
assert.equal(build({config}).ios.bundleIdentifier,config.ios.bundleIdentifier+'.preview')
assert.equal(build({config}).android.package,config.android.package+'.preview')
console.log('Mobile origin and build profile checks passed')
