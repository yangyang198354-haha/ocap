import {it,expect} from 'vitest'
import {createProcessState,reduceProcess,restoreProcess} from '../src/shared/cyberProcess.js'
const e=(seq,status,task_id='t1',extra={})=>({seq,type:'process',data:{version:1,request_id:'q',attempt:1,kind:'task',status,task_id,expert:'case',skill:'case_knowledge',depends_on:[],...extra}})
it('US447-450 AC473-476 actual tasks, dedupe, isolation and cancelled restore',()=>{
 let s=createProcessState('q');expect(s.events).toHaveLength(0)
 s=reduceProcess(s,e(1,'COMPLETE'));s=reduceProcess(s,e(1,'COMPLETE'));s=reduceProcess(s,e(2,'WAITING','t2',{depends_on:['t1']}))
 expect(s.events).toHaveLength(2);expect(s.events[1].title).toContain('t1');expect(s.events[0].status).toBe('COMPLETE')
 expect(reduceProcess(s,e(99,'RUNNING','t3',{request_id:'other'}))).toEqual(s)
 s=restoreProcess({state:'CANCELLED',last_seq:8,events:[e(1,'COMPLETE')]},'q');expect(s.terminal).toBe(true)
 expect(reduceProcess(s,e(9,'RUNNING')).events[0].status).toBe('COMPLETE')
})
