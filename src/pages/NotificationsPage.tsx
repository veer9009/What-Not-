import { Bell, RefreshCw, CheckCheck } from 'lucide-react';
import { useCallback, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api, errorMessage, identifier } from '../api/client';
import { DashboardShell, PageTop, EmptyState } from '../components/Shared';
import { ErrorNotice, Loading } from '../components/ApiStates';
import { useAuth } from '../state/AuthContext';
import { useResource } from '../state/useResource';
import { refreshNotificationCount } from '../state/notificationEvents';

interface Notice{id:string;kind:string;entity_type:string;entity_id:string;title:string;body:string;created_at:string;read_at:string|null}
export function NotificationsPage(){
  const {user,sessionKey}=useAuth();const role=user!.role.toLowerCase() as 'buyer'|'seller'|'admin';
  return <RecipientNotifications key={`${user!.id}:${sessionKey}`} role={role}/>;
}
function RecipientNotifications({role}:{role:'buyer'|'seller'|'admin'}){
  const [offset,setOffset]=useState(0);const [busy,setBusy]=useState(false);const pending=useRef(false);const [error,setError]=useState('');
  const load=useCallback(async()=>{const [items,count]=await Promise.all([
    api<Notice[]>(`/notifications?offset=${offset}&limit=50`),api<{count:number}>('/notifications/unread-count')]);return{items,count:count.count};},[offset]);
  const resource=useResource(load);
  async function read(id?:string){if(pending.current)return;pending.current=true;setBusy(true);setError('');
    try{await api(id?`/notifications/${identifier(id)}/read`:'/notifications/read-all',{method:'PATCH'});refreshNotificationCount();await resource.reload();}
    catch(reason){setError(errorMessage(reason));}finally{pending.current=false;setBusy(false);}}
  function destination(item:Notice){
    if(role==='admin')return '/admin/operations';
    if(item.entity_type==='order'){try{return `/${role}/orders/${identifier(item.entity_id)}`;}catch{return null;}}
    if(item.entity_type.startsWith('professional'))return `/${role}/professional`;
    if(item.entity_type.startsWith('creative'))return `/${role}/creative`;
    if(item.entity_type.startsWith('property'))return `/${role}/properties/requests`;
    return null;
  }
  return <DashboardShell role={role}><PageTop eyebrow="Your updates" title="Notifications"/>{error&&<ErrorNotice message={error}/>}
    {resource.loading?<Loading/>:resource.error?<ErrorNotice message={resource.error} retry={()=>void resource.reload()}/>:resource.data&&<>
      <div className={role==='seller'?"seller-notification-toolbar":undefined}><p><strong>{resource.data.count}</strong> unread</p><button className="btn btn-outline" disabled={busy||resource.data.count===0} onClick={()=>void read()}>{role==='seller'&&<CheckCheck size={16} aria-hidden="true"/>}Mark all as read</button></div>
      {resource.data.items.length?resource.data.items.map(item=>{const target=destination(item);return <article className={role==='seller'?`panel seller-notification-card ${item.read_at?"":"is-unread"}`:"panel"} key={item.id}>{role==='seller'&&<span className="seller-notice-icon"><Bell size={21} aria-hidden="true"/></span>}<div><h2>{item.title}</h2><p className={role==='seller'?'seller-read-indicator':undefined}>{item.read_at?'Read':'Unread'}</p><p>{item.body}</p><p><time dateTime={item.created_at}>{new Date(item.created_at).toLocaleString()}</time></p><div className="form-actions">{target&&<Link className="text-link" to={target}>View update</Link>}{!item.read_at&&<button className="btn btn-outline" disabled={busy} onClick={()=>void read(item.id)}>Mark as read</button>}</div></div></article>;}):<EmptyState title="No notifications on this page" description="Order and marketplace updates will appear here."/>}
    </>}{(role!=='seller'||offset>0||(resource.data?.items.length??0)>=50)&&<div className="form-actions"><button className="btn btn-outline" disabled={offset===0||busy} onClick={()=>setOffset(Math.max(0,offset-50))}>Previous updates</button><button className="btn btn-outline" disabled={busy||resource.loading||!resource.data||resource.data.items.length<50} onClick={()=>setOffset(offset+50)}>More updates</button></div>}<button className="btn btn-outline" disabled={busy||resource.loading} onClick={()=>{refreshNotificationCount();void resource.reload();}}>{role==='seller'&&<RefreshCw size={16} aria-hidden="true"/>}Refresh notifications</button></DashboardShell>;
}
