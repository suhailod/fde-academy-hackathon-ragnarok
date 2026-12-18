"""Generate a candidate audio transcript, then bind a reviewed transcript to its source.
Never use expected answers as transcript evidence.
"""
from pathlib import Path
import argparse,hashlib,json
def main():
 p=argparse.ArgumentParser();p.add_argument('--data-dir',default='data');p.add_argument('--model',default='base');p.add_argument('--reviewed',type=Path);p.add_argument('--candidate',type=Path,default=Path('eval/audio-candidate.txt'));a=p.parse_args()
 src=next(Path(a.data_dir).glob('documents/19_Helpline_Recordings/*.wav'))
 cache=Path('app/cache');cache.mkdir(exist_ok=True)
 if a.reviewed:
  transcript=a.reviewed.read_text(encoding='utf-8').strip()
  if not transcript:raise ValueError('Reviewed transcript is empty')
  out=cache/(src.name+'.txt');out.write_text(transcript,encoding='utf-8')
  manifest=cache/'manifest.json';m=json.loads(manifest.read_text()) if manifest.exists() else {}
  m[src.name]={'sha256':hashlib.sha256(src.read_bytes()).hexdigest(),'text_file':out.name,'method':'participant-reviewed audio transcript'}
  manifest.write_text(json.dumps(m,indent=2));print('Reviewed transcript saved. Restart service and re-test E5.');return
 from faster_whisper import WhisperModel
 model=WhisperModel(a.model,device='cpu',compute_type='int8')
 seg,_=model.transcribe(str(src),beam_size=5)
 a.candidate.parent.mkdir(parents=True,exist_ok=True);a.candidate.write_text('\n'.join(f'[{s.start:.1f}–{s.end:.1f}] {s.text}' for s in seg),encoding='utf-8')
 print('Candidate produced; manually verify the actual recording before using --reviewed.')
if __name__=='__main__':main()
