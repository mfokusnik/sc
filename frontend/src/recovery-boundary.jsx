import React from 'react';
import {recoveryRecord} from './recovery-model.js';

// A failed page must not take down the entire workspace. A lazy module rejected
// by the browser may require an explicit document reload after a deployment.
export class RecoveryBoundary extends React.Component{
 state={error:null,retrying:false,at:null};
 static getDerivedStateFromError(error){return {error,retrying:false,at:new Date().toISOString()}}
 componentDidCatch(error){
  const record=recoveryRecord(this.props.scope,error,this.state.at);
  try{const key='sc:ui-failures';const old=JSON.parse(sessionStorage.getItem(key)||'[]');sessionStorage.setItem(key,JSON.stringify([...(Array.isArray(old)?old:[]),record].slice(-20)))}catch{}
  console.error('[SC] UI recovery',record);
 }
 mayReset=()=>!!this.props.isDirty&&!this.props.isDirty()||window.confirm('Несохранённые изменения могут быть потеряны. Продолжить?');
 retry=async()=>{
  if(this.state.retrying||!this.mayReset())return;
  this.setState({retrying:true});
  try{await this.props.onRetry?.()}catch{}
  this.setState({error:null,retrying:false});
 };
 reload=()=>{if(window.confirm('Обновить страницу? Несохранённые изменения во всех открытых разделах могут быть потеряны.'))window.location.reload()};
 render(){
  if(!this.state.error)return this.props.children;
  const record=recoveryRecord(this.props.scope,this.state.error,this.state.at);
  return <section className="sc-recovery" role="alert"><h2>Не удалось открыть раздел</h2><p>{this.props.scope==='application'?'Повторите загрузку рабочего пространства или обновите страницу.':'Попробуйте открыть другой раздел или повторить загрузку.'}</p><p>Перед повторной попыткой проверьте, были ли сохранены последние изменения. Операции записи автоматически не повторяются.</p><div className="sc-recovery-actions"><button type="button" onClick={this.retry} disabled={this.state.retrying}>{this.state.retrying?'Повторяем…':'Повторить'}</button><button type="button" onClick={this.reload}>Обновить страницу</button></div><small>Диагностика: {record.scope} · {record.kind} · {record.at}</small></section>
 }
}
