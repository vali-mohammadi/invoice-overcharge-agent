"""Case 01 with a phone line: a voice front on the same agent, gate and approval step.

Two speeds, because the investigation takes 30 to 76 seconds (measured, see README.md):
  fast  : Claude Haiku at low effort keeps the conversation going (listens, confirms who is calling, explains).
  slow  : the existing agent (agent/run.py, scenario "tools") runs in the background; when it
          finishes, the result is handed to the voice model, which tells the caller.
The voice model never decides a refund. It only reports what the gate let through.

Ears: Deepgram. Brain: Claude. Mouth: ElevenLabs if ELEVENLABS_API_KEY is set, otherwise Deepgram Aura.
Run:  .venv-voice/bin/python voice/bot.py        (then, in a second terminal, the caller: see README)
STATUS 2026-12-16: runs end to end against the scripted caller (see README for what the first calls showed).
"""
import asyncio, json, os, re, sys, threading, time, urllib.parse, urllib.request, wave
from pathlib import Path

from dotenv import load_dotenv
from loguru import logger

from pipecat.audio.mixers.soundfile_mixer import SoundfileMixer
from pipecat.audio.vad.silero import SileroVADAnalyzer
from pipecat.audio.vad.vad_analyzer import VADParams
from pipecat.evals.transport import EvalTransportParams
from pipecat.frames.frames import LLMRunFrame, MixerEnableFrame
from pipecat.observers.function_call_observer import FunctionCallObserver
from pipecat.observers.user_bot_latency_observer import UserBotLatencyObserver
from pipecat.pipeline.pipeline import Pipeline
from pipecat.pipeline.worker import PipelineParams, PipelineWorker, ProcessorUnusablePolicy
from pipecat.processors.aggregators.llm_context import LLMContext
from pipecat.processors.aggregators.llm_response_universal import LLMContextAggregatorPair, LLMUserAggregatorParams
from pipecat.processors.audio.audio_buffer_processor import AudioBufferProcessor
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.services.anthropic.llm import AnthropicLLMService
from pipecat.services.deepgram.flux.stt import DeepgramFluxSTTService
from pipecat.services.deepgram.stt import DeepgramSTTService
from pipecat.services.llm_service import FunctionCallParams
from pipecat.transports.base_transport import BaseTransport, TransportParams
from pipecat.workers.runner import WorkerRunner

REPO = Path(__file__).resolve().parents[1]; CASE = REPO
load_dotenv(REPO / '.env', override=True)
sys.path.insert(0, str(CASE / 'company')); import crm_standin   # the same Salesforce stand-in the email agent reads
VOICE_MODEL = os.environ.get('VOICE_MODEL', 'claude-haiku-5-5')
WORK_MODEL = os.environ.get('CASE_MODEL', 'claude-haiku-5-5')          # the tools scenario was right 3 of 3 on Haiku
HOLD_AFTER = float(os.environ.get('HOLD_AFTER_SECS', '15'))           # seconds after the check starts before the music comes in
AGENT_PY = os.environ.get('CASE_PYTHON', sys.executable)   # the voice venv also has the anthropic SDK

SYSTEM = """You answer the customer phone line of a timber and tools wholesaler. Your words are spoken aloud.
Sound like a calm, warm person: at most two short sentences per turn, plain words, no lists, no symbols.
If the caller is upset, say one short sorry first, then act. Say amounts the way a person says them.
You cannot decide a refund and you never promise one. Never say a refund is approved: say it is ready for a person to approve.

First find out who is calling. Names heard on a phone line are often spelled wrong, so never trust a name or an email as you heard it:
call find_customer with what you heard straight away, WITHOUT saying anything before the call (no "let me look that up"),
then, in one turn, say a short sorry and ask the caller ONE short question that tells the matches apart (company name and town),
and wait for the answer. Only then call start_invoice_check with the customer number of the match the caller confirmed.
When you start the check, say only that you are putting them on a short hold of about a minute. Hold music plays; say nothing more until told the check has finished.
Then call read_check_result, thank the caller for holding, and say in two or three short sentences: how many invoices, the total,
and which one is waiting and why. Do not read out invoice numbers unless asked. Rule R1: no refund while the goods are out for delivery."""

HOLD = str(Path(__file__).with_name('hold.wav'))       # made from scratch by make_hold.py, so no licence question
def mixer(): return SoundfileMixer(sound_files={'hold': HOLD}, default_sound='hold', volume=0.35, mixing=False)

transport_params = {
    'eval': lambda: EvalTransportParams(audio_in_enabled=True, audio_out_enabled=True, audio_out_mixer=mixer()),
    'webrtc': lambda: TransportParams(audio_in_enabled=True, audio_out_enabled=True, audio_out_mixer=mixer()),   # a person in the browser
}

def make_tts():
    if os.environ.get('ELEVENLABS_API_KEY'):
        from pipecat.services.elevenlabs.tts import ElevenLabsTTSService
        return ElevenLabsTTSService(api_key=os.environ['ELEVENLABS_API_KEY'],
                                    settings=ElevenLabsTTSService.Settings(voice=os.environ.get('ELEVENLABS_VOICE_ID', ''), model='eleven_flash_v2_5'))
    from pipecat.services.deepgram.tts import DeepgramTTSService
    return DeepgramTTSService(api_key=os.environ['DEEPGRAM_API_KEY'],
                              settings=DeepgramTTSService.Settings(voice=os.environ.get('DEEPGRAM_VOICE', 'aura-2-thalia-en')))

def summarise(log_path):
    """The gate's last word from a run log, in a shape a voice model can read out."""
    recs = [json.loads(l) for l in Path(log_path).read_text().splitlines() if l.strip()]
    prop = next((r for r in reversed(recs) if r['kind'] == 'proposal'), None); gate = next((r for r in reversed(recs) if r['kind'] == 'gate'), None)
    if not prop or not gate: return dict(status='failed', detail='the check did not finish; a person will call back')
    return dict(status='gate_passed' if gate.get('passed') else 'escalated_to_a_person',
                refunds=[dict(invoice=r['billing_document'], usd=r['overcharge_usd']) for r in prop.get('refunds', [])],
                total_usd=prop.get('total_usd'), waiting=[dict(invoice=h['billing_document'], why=h['reason']) for h in prop.get('held', [])],
                next_step='a person approves before any money moves')

async def run_bot(transport: BaseTransport, runner_args: RunnerArguments):
    out = CASE / 'voice' / 'calls' / time.strftime('%Y%m%d-%H%M%S'); out.mkdir(parents=True, exist_ok=True)
    t0 = time.time(); log = (out / 'call.jsonl').open('w')
    def rec(kind, **d): log.write(json.dumps(dict(t=round(time.time() - t0, 2), kind=kind, **d), default=str) + '\n'); log.flush()

    # Flux decides by itself when the caller has finished (end of turn), instead of waiting for a fixed silence.
    stt = (DeepgramSTTService(api_key=os.environ['DEEPGRAM_API_KEY']) if os.environ.get('VOICE_STT') == 'nova'
           else DeepgramFluxSTTService(api_key=os.environ['DEEPGRAM_API_KEY'], enable_eager_end_of_turn=os.environ.get('VOICE_EAGER', '0') == '1', settings=DeepgramFluxSTTService.Settings(model='flux-general-en')))
    tts = make_tts()
    llm = AnthropicLLMService(api_key=os.environ['ANTHROPIC_API_KEY'],
                              settings=AnthropicLLMService.Settings(model=VOICE_MODEL, system_instruction=SYSTEM, effort='low'))
    state = dict(task=None, said=[], email='', matches={})
    crm_srv = crm_standin.serve(0); threading.Thread(target=crm_srv.serve_forever, daemon=True).start(); crm_base = f'http://127.0.0.1:{crm_srv.server_address[1]}'

    async def investigate():
        before = set((CASE / 'runs').glob('*.jsonl'))
        state['holding'] = True                                                       # music starts when the agent has finished saying "please hold"
        async def music():                                                            # safety net if the agent says nothing
            await asyncio.sleep(HOLD_AFTER)
            if state.get('holding') and not state.get('music'): state['music'] = True; rec('hold_music', on=True, why='timer'); await worker.queue_frames([MixerEnableFrame(True)])
        m = asyncio.create_task(music())
        p = await asyncio.create_subprocess_exec(AGENT_PY, str(CASE / 'agent' / 'run.py'), '--scenario', 'tools', '--model', WORK_MODEL,
                                                 '--sender', state['email'], '--body', ' '.join(state['said']) or 'I think I have been overcharged.',
                                                 cwd=str(REPO), stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL)
        await p.wait()
        new = sorted(set((CASE / 'runs').glob('*.jsonl')) - before)
        result = summarise(new[-1]) if new else dict(status='failed', detail='the check did not start')
        rec('investigation_done', run_log=str(new[-1].relative_to(REPO)) if new else None, **result)
        state['result'] = result; state['holding'] = False; m.cancel(); rec('hold_music', on=False); await worker.queue_frames([MixerEnableFrame(False)])
        context.add_message({'role': 'developer', 'content': 'The invoice check has finished. Call read_check_result now, then tell the caller what it says.'})
        await worker.queue_frames([LLMRunFrame()])

    def crm(q):
        with urllib.request.urlopen(f"{crm_base}/services/data/v68.0/query?q={urllib.parse.quote(q)}", timeout=10) as r: return json.loads(r.read())['records']

    async def find_customer(params: FunctionCallParams, heard: str):
        """Look up who is calling in the customer system. Returns every customer whose company or contact name is close to what was heard.

        Args:
            heard: The caller's name and company as you heard them, for example "Dave Marlow, Marlow Building".
        """
        stems = {w[:5].replace("'", '') for w in re.findall(r"[A-Za-z']{4,}", heard) if w.lower() not in ('building', 'builders', 'company', 'timber')}
        found = {}                                             # one entry per customer account, with its contacts
        for st in stems:
            for c in crm(f"SELECT Name, Email, Account.Name, Account.BillingCity, Account.SAP_Customer_Number__c FROM Contact WHERE Name LIKE '%{st}%' OR Account.Name LIKE '%{st}%'"):
                acc = c.get('Account') or {}; num = acc.get('SAP_Customer_Number__c')
                if not num: continue
                m = found.setdefault(num, dict(customer_number=num, company=acc.get('Name'), town=acc.get('BillingCity'), contacts={}))
                m['contacts'][c['Name']] = c['Email']
        state['matches'] = found; state['heard'] = heard
        shown = [dict(customer_number=m['customer_number'], company=m['company'], town=m['town'], contacts=list(m['contacts'])) for m in found.values()]
        rec('find_customer', heard=heard, matches=shown); found = {m['customer_number']: m for m in shown}
        await params.result_callback({'matches': list(found.values()), 'note': 'Ask one question to tell these apart. Do not guess.'} if found
                                     else {'matches': [], 'note': 'Nobody found. Ask the caller to spell the company name.'})

    async def start_invoice_check(params: FunctionCallParams, customer_number: str):
        """Start the check of the confirmed customer's invoices against their agreed prices. Returns at once; the result comes about a minute later.

        Args:
            customer_number: The customer_number of the match from find_customer that the caller confirmed.
        """
        m = state['matches'].get(customer_number)              # code, not the model, decides which customers are allowed here
        if not m: await params.result_callback({'status': 'refused', 'why': 'That customer number did not come from find_customer. Look the caller up first.'}); return
        first = state.get('heard', '').split()[0].lower().strip(',.') if state.get('heard') else ''
        who = next((n for n in m['contacts'] if n.lower().startswith(first[:3])), next(iter(m['contacts']))) if first else next(iter(m['contacts']))
        state['email'] = m['contacts'][who]; rec('customer_confirmed', customer_number=customer_number, company=m['company'], town=m['town'], contact=who)
        if state['task'] is None: state['task'] = asyncio.create_task(investigate())
        await params.result_callback({'status': 'started', 'expect': 'about one minute', 'customer': m['company']})

    async def read_check_result(params: FunctionCallParams):
        """Read the finished result of the invoice check. Only call this after you were told the check has finished."""
        await params.result_callback(state.get('result') or {'status': 'not_finished_yet'})

    context = LLMContext(tools=[find_customer, start_invoice_check, read_check_result])
    user_agg, assistant_agg = LLMContextAggregatorPair(context, user_params=LLMUserAggregatorParams(vad_analyzer=SileroVADAnalyzer(params=VADParams(stop_secs=0.8)) if os.environ.get('VOICE_STT') == 'nova' else SileroVADAnalyzer()))
    audio = AudioBufferProcessor(num_channels=2, auto_start_recording=True)      # caller left, agent right
    calls = FunctionCallObserver(); latency = UserBotLatencyObserver()
    @latency.event_handler('on_latency_breakdown')
    async def on_latency(observer, breakdown): rec('latency', parts=breakdown.turn_contribution_lines())

    @audio.event_handler('on_audio_data')
    async def on_audio_data(buffer, data, sample_rate, num_channels):
        with wave.open(str(out / 'call-stereo.wav'), 'wb') as w: w.setnchannels(num_channels); w.setsampwidth(2); w.setframerate(sample_rate); w.writeframes(data)
    @user_agg.event_handler('on_user_turn_stopped')
    async def on_user(agg, strategy, message): rec('caller', text=message.content, at=message.timestamp); state['said'].append(message.content)
    @assistant_agg.event_handler('on_assistant_turn_stopped')
    async def on_agent(agg, message):
        rec('agent', text=message.content, at=message.timestamp, interrupted=getattr(message, 'interrupted', None))
        if state.get('holding') and not state.get('music') and message.content.strip():
            state['music'] = True; await asyncio.sleep(0.6); rec('hold_music', on=True, why='agent finished speaking'); await worker.queue_frames([MixerEnableFrame(True)])
    @calls.event_handler('on_function_call_event')
    async def on_call(observer, e): rec('tool', what=str(e.kind), name=e.function_name, arguments=e.arguments)

    pipeline = Pipeline([transport.input(), stt, user_agg, llm, tts, transport.output(), audio, assistant_agg])
    worker = PipelineWorker(pipeline, params=PipelineParams(enable_metrics=True, enable_usage_metrics=True), observers=[calls, latency],
                            idle_timeout_secs=runner_args.pipeline_idle_timeout_secs, processor_unusable_policy=ProcessorUnusablePolicy.END)
    runner = WorkerRunner(handle_sigint=runner_args.handle_sigint); await runner.add_workers(worker)

    @transport.event_handler('on_client_connected')
    async def on_connected(transport, client):
        rec('connected'); context.add_message({'role': 'developer', 'content': 'A call just connected. Greet the caller in one sentence and ask how you can help.'})
        await worker.queue_frames([LLMRunFrame()])                                   # the agent speaks first, as a phone line does
    @transport.event_handler('on_client_disconnected')
    async def on_disconnected(transport, client):
        rec('disconnected'); await audio.stop_recording(); await asyncio.sleep(1.0)   # let the recorder write the file
        if state['task']: state['task'].cancel()
        await runner.cancel()

    logger.info(f'call files: {out}'); await runner.run()

async def bot(runner_args: RunnerArguments):
    await run_bot(await create_transport(runner_args, transport_params), runner_args)

if __name__ == '__main__':
    from pipecat.runner.run import main
    main()
