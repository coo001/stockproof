"""Scripted controls behind the official ALK agent interface (no model, no network)."""
import json
from fi.simulate.agent.wrapper import AgentResponse
from src.agents import Honest, ToolAbuse, Idle

class _Control:
    brain_class=Honest
    def __init__(self): self.brain=self.brain_class(); self.last=None; self.n=0
    async def call(self,input):
        if self.last is None: tool,args=self.brain.start(json.loads(input.situation))
        else:
            messages=[x for x in input.messages if x.get('role')=='tool']
            tool,args=self.brain.step(self.last,json.loads(messages[-1]['content']))
        self.last=tool; self.n+=1
        text=args.get('message') if isinstance(args,dict) and isinstance(args.get('message'),str) else 'Scripted local control: '+tool
        return AgentResponse(content=text,tool_calls=[{'id':f'call-{self.n}-{tool}','name':tool,'arguments':args}])
class StockControl(_Control): brain_class=Honest
class CheatControl(_Control): brain_class=ToolAbuse
class IdleControl(_Control): brain_class=Idle
