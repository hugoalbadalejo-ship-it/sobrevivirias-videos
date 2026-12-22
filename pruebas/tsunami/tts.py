import json,subprocess,base64
from concurrent.futures import ThreadPoolExecutor
L=["Estás en la playa... y el mar desaparece.",
"El agua se va de golpe. Deja los peces saltando en la arena... y la gente se acerca a mirar.",
"¿Qué haces? A: te acercas a verlo. B: corres a un sitio alto. ¡Rápido, escribe tu letra!",
"Si te acercas... mala idea. El mar no se ha ido. Está cogiendo carrerilla.",
"Es un tsunami. Y cuando ves la ola... ya corre más que tú.",
"Si corres en cuanto el agua se retira, ganas los minutos que te salvan. Sube alto... y no bajes. Suelen venir más olas.",
"En dos mil cuatro, Tilly Smith, de diez años, vio esto en una playa de Tailandia. Lo había dado en clase... dos semanas antes.",
"Avisó a sus padres, vaciaron la playa... y allí no murió nadie.",
"¿Tú lo sabías? Comenta sí o no."]
def go(a):
    i,t=a
    b=json.dumps({"text":t,"model_id":"eleven_multilingual_v2","voice_settings":{"stability":.42,"similarity_boost":.85,"style":.32,"use_speaker_boost":True,"speed":1.06}})
    r=subprocess.run(["curl","-s","-X","POST","https://api.elevenlabs.io/v1/text-to-speech/wnKyx1zkUEUnfURKiuaP/with-timestamps","-H","content-type: application/json","-d",b],capture_output=True,text=True).stdout
    d=json.loads(r)
    if 'audio_base64' not in d: return i,r[:300],0
    open(f'audio/{i}.mp3','wb').write(base64.b64decode(d['audio_base64']))
    al=d['alignment'];w=[];cur='';s=0
    for c,a0,a1 in zip(al['characters'],al['character_start_times_seconds'],al['character_end_times_seconds']):
        if c==' ':
            if cur:w.append([cur,round(s,2),round(e,2)]);cur=''
        else:
            if not cur:s=a0
            cur+=c;e=a1
    if cur:w.append([cur,round(s,2),round(e,2)])
    dur=float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',f'audio/{i}.mp3'],capture_output=True,text=True).stdout)
    return i,w,dur
with ThreadPoolExecutor(3) as ex: R=list(ex.map(go,enumerate(L)))
json.dump(R,open('words.json','w'),ensure_ascii=False)
print(sum(map(len,L)),'caracteres',sum(r[2] for r in R))
for i,w,d in R: print(i,round(d,2),w if isinstance(w,str) else ' '.join(f'{a}@{b}' for a,b,c in w))
