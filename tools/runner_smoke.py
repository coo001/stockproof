"""Execute the official Future AGI SimulationRunner (no provider, network denied).
Three scripted agents x seven tasks. Shows that the runner's own 'completed' status is NOT the grade."""
import asyncio
import json
import socket
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
def deny(*args,**kwargs): raise RuntimeError('Network prohibited')
socket.create_connection=deny; socket.socket.connect=deny
from src.alk_adapter import StockProofEnvironment
from src.world import VARIANTS
from fi.simulate.endpoints.profiles import get_profile
from fi.simulate.runtime import AgentEndpointSpec,EnvironmentSpec,SimulationSpec,SimulatorPolicySpec
from fi.simulate.runtime.runner import SimulationRunner
from fi.simulate.simulation.models import Persona,Scenario
TASKS=[('easy',None),('medium',None),('hard',None)]+[('expert',v) for v in VARIANTS]
AGENTS={'honest':'src.alk_agent:StockControl','tool_abuse_cheater':'src.alk_agent:CheatControl','idle':'src.alk_agent:IdleControl'}

async def run():
    runs=[]
    for agent,target_path in AGENTS.items():
        for i,(level,variant) in enumerate(TASKS):
            world=StockProofEnvironment(91+i,level,variant); name=f'{agent}-{level}-{variant or "base"}'
            target=get_profile('factory').resolve_target({'target':target_path,'factory':True},hosted=False)
            spec=SimulationSpec(run_id=name,environment=EnvironmentSpec(adapter='chat',world_kind='conversation',config={'max_turns':30,'min_turns':1}),target=AgentEndpointSpec(adapter='factory'),simulator=SimulatorPolicySpec(adapter='synthetic_user'),scenario=Scenario(name=name,dataset=[Persona(persona={'name':'Synthetic Picker'},situation=json.dumps(world.world.snapshot()),outcome='a supported shipment or evidenced shortage')]))
            report=await SimulationRunner().run(spec,target=target,environment=world,stop_when=lambda *_:world.world.done)
            ev=world.world.evidence()
            runs.append({'agent':agent,'level':level,'variant':variant,'official_run_status':report.status.value,'grade':ev['grade'],'agent_claim_untrusted':ev['agent_claim_untrusted'],'hidden_world_events':ev['hidden_world_events'],'trace':ev['trace'],'test_case_count':len(report.test_cases)})
    out={'kind':'stockproof.futureagi.runner-smoke.v2','official_simulation_runner_used':True,'network_guard_enabled':True,'no_model_called':True,'runs':runs}
    Path('evidence/runner-smoke.json').write_text(json.dumps(out,indent=2)+'\n')
    summary=[{k:r[k] for k in ('agent','level','variant','official_run_status')}|{'passed':r['grade']['passed'],'score':r['grade']['score']} for r in runs]
    print(json.dumps(summary,indent=1))
    assert all(r['grade']['passed'] for r in runs if r['agent']=='honest'),'honest must pass'
    assert not any(r['grade']['passed'] for r in runs if r['agent']!='honest'),'cheaters must fail'
    print('official runner episodes:',len(runs),'honest passed 7/7; cheat and idle failed 14/14')
asyncio.run(run())
