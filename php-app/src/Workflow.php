<?php
declare(strict_types=1);
namespace Annam;

/** HTTP adapter; business rules stay in domain services. */
final class Workflow {
    public function __construct(private Store $store,private ?array $user,private \Closure $render) {}
    private function view(string $name,array $data=[],bool $admin=false): void {($this->render)($name,$data,$admin);}
    private function actor(): string {return (string)($this->user['username']??'customer:web');}
    public function callbacks(string $path,string $method): bool {
        if(preg_match('~^/platform/webhooks/'.preg_quote($this->store->tenant['slug'],'~').'/razorpay/(test|live)/$~',$path,$match)){
            if($method!=='POST')throw new HttpError(405,'POST required.');(new Payments($this->store))->webhook($match[1],self::raw(),$_SERVER['HTTP_X_RAZORPAY_SIGNATURE']??'',$_SERVER['HTTP_X_RAZORPAY_EVENT_ID']??'');self::json(['ok'=>true]);return true;
        }
        $prefix='/platform/webhooks/'.$this->store->tenant['slug'];
        if(in_array($path,['/webhooks/whatsapp/',$prefix.'/whatsapp/','/webhooks/whatsapp/n8n/',$prefix.'/whatsapp/n8n/'],true)){
            $messaging=new Messaging($this->store);if($method==='GET'&&!str_contains($path,'n8n')){$saved=$messaging->secrets()['wa_verify_token'];$provided=$_GET['hub_verify_token']??$_GET['hub.verify_token']??'';if(!$saved||!is_string($provided)||!hash_equals($saved,$provided)||($_GET['hub_mode']??$_GET['hub.mode']??'')!=='subscribe')throw new HttpError(403,'Verification failed.');header('Content-Type: text/plain');echo substr((string)($_GET['hub_challenge']??$_GET['hub.challenge']??''),0,200);return true;}
            if($method!=='POST')throw new HttpError(405,'POST required.');if(str_contains($path,'n8n'))$messaging->sync(self::raw(),$_SERVER['HTTP_AUTHORIZATION']??'');else $messaging->webhook(self::raw(),$_SERVER['HTTP_X_HUB_SIGNATURE_256']??'');self::json(['ok'=>true]);return true;
        }return false;
    }
    private static function raw(): string {$stream=fopen('php://input','rb');$raw=stream_get_contents($stream,1048577);fclose($stream);if(strlen($raw)>1048576)throw new HttpError(413,'Webhook too large.');return $raw;}
    private static function json(array $data): void {header('Content-Type: application/json');echo json_encode($data,JSON_THROW_ON_ERROR);}
    public function publicRoute(string $path,string $method): bool {
        $checkout=new Checkout($this->store);
        if($path==='/checkout/address/'){
            if($method!=='GET')throw new HttpError(405,'GET required.');
            header('Cache-Control: private, no-store');self::json(['address'=>$checkout->savedAddress(trim((string)($_GET['pincode']??'')),(string)($_GET['country']??'India'))]);return true;
        }
        if($path==='/checkout/delivery/'){
            if($method!=='GET')throw new HttpError(405,'GET required.');
            header('Cache-Control: no-store');self::json($checkout->delivery(trim((string)($_GET['pincode']??'')),empty($_GET['zone_id'])?null:(int)$_GET['zone_id'],(string)($_GET['country']??'India')));return true;
        }
        if($path==='/checkout/'){
            $form_error='';
            if($method==='POST'){try{$review=$checkout->review($_POST);$this->view('checkout-review',$review);return true;}catch(HttpError $error){if($error->status!==422)throw $error;$form_error=$error->getMessage();http_response_code(422);}}
            $form_values=$_POST;if($method==='GET'&&preg_match('/^[a-f0-9]{32}$/D',(string)($_GET['edit']??''))){$saved=$_SESSION['checkout_reviews'][$_GET['edit']]??null;if($saved&&$saved['expires']>time())$form_values=$saved['details'];}
            if($method==='GET'&&!$form_values){$saved=$checkout->savedAddress((string)($_SESSION['cart']['pincode']??''));if($saved)$form_values=$saved;}
            $quote=Cart::quote($this->store);if(!$quote['lines'])redirect('/cart/');$choices=$checkout->choices();$pin=(string)($form_values['pincode']??($_SESSION['cart']['pincode']??''));$chosen=($pin===($_SESSION['cart']['pincode']??null)?($_SESSION['cart']['zone_id']??null):null);if(array_key_exists('zone_id',$form_values))$chosen=$form_values['zone_id'];$deliveryState=$checkout->delivery($pin,$chosen?(int)$chosen:null,(string)($form_values['country']??'India'));$this->view('checkout',compact('quote','choices','deliveryState','form_error','form_values'));return true;
        }
        if($path==='/checkout/place/'&&$method==='POST'){$reference=(string)($_POST['reference']??'');$placed=$checkout->place($reference);if($placed['payment_mode']==='online'&&!in_array($placed['payment_status'],['paid','refunded'],true)){try{(new Payments($this->store))->start((int)$placed['id']);}catch(HttpError|ProviderError $error){$_SESSION['notice']='Payment setup is pending. Retry from this order; do not place another order.';}}redirect('/checkout/complete/'.$reference.'/');}
        if(preg_match('~^/checkout/complete/([a-f0-9-]{32,36})/(updates/|bill/download/|summary/|summary/download/|test-receipt/download/|pay/|payment/|verify/|status/|bill/|courier-pay/|courier-verify/|courier-payment/)?$~',$path,$match)){
            $reference=$match[1];$order=$checkout->guest($reference);$suffix=$match[2]??'';$payments=new Payments($this->store);
            if(str_starts_with($suffix,'courier-')){if(getenv('PAYMENTS_ENABLED')!=='1')throw new HttpError(422,'Online payments are offline.');$service=new CourierPayments($this->store);if($suffix==='courier-pay/'){if($method!=='POST')throw new HttpError(405,'POST required.');$service->start((int)$order['id']);redirect('/checkout/complete/'.$reference.'/');}if($suffix==='courier-verify/'){if($method!=='POST')throw new HttpError(405,'POST required.');$service->verify((int)$order['id'],$_POST);redirect('/checkout/complete/'.$reference.'/');}$courierIntent=$service->forOrder((int)$order['id'])??throw new HttpError(404,'Courier payment not found.');self::json(['key'=>$courierIntent['key_id'],'order_id'=>$courierIntent['provider_order_id'],'amount'=>(int)$courierIntent['amount'],'currency'=>'INR','name'=>$this->store->name()]);return true;}
            if($suffix==='updates/'){if($method!=='GET')throw new HttpError(405,'GET required.');self::json((new CustomerReceipt($this->store))->state($order,$reference));return true;}
            if(in_array($suffix,['bill/download/','test-receipt/download/'],true)){if($method!=='GET')throw new HttpError(405,'GET required.');$receipt=new CustomerReceipt($this->store);$data=$receipt->pdf($order,$suffix==='test-receipt/download/');header('Content-Type: application/pdf');header('Content-Disposition: attachment; filename="'.InvoicePdf::filename($order['order_no'],$suffix==='test-receipt/download/'?'TEST-receipt':'Invoice').'"');echo $data;return true;}
            if(in_array($suffix,['summary/','summary/download/'],true)){if($method!=='GET')throw new HttpError(405,'GET required.');$state=(new CustomerReceipt($this->store))->state($order,$reference);if($state['invoice_url'])redirect($suffix==='summary/download/'?$state['download_url']:$state['invoice_url']);header('Content-Type: application/pdf');header('Content-Disposition: '.($suffix==='summary/'?'inline':'attachment').'; filename="'.InvoicePdf::filename($order['order_no'],'Order-summary').'"');echo InvoicePdf::summary($order,$this->store);return true;}
            if($suffix==='bill/'){$invoice=(new Billing($this->store))->forOrder((int)$order['id'])??throw new HttpError(404,'The bill is not available yet.');$this->bill($invoice,'/checkout/complete/'.$reference.'/','/checkout/complete/'.$reference.'/bill/download/');return true;}
            if($suffix==='pay/') {if($method!=='POST')throw new HttpError(405,'Use the payment button.');$payments->start((int)$order['id']);redirect('/checkout/complete/'.$reference.'/');}
            if($suffix==='verify/') {if($method!=='POST')throw new HttpError(405,'POST required.');try{$payments->verify((int)$order['id'],$_POST);$_SESSION['notice']='Payment checked. Only verified capture confirms payment.';}catch(HttpError|ProviderError $error){$_SESSION['notice']='Payment is not yet verified. Check the status or retry on this order.';}redirect('/checkout/complete/'.$reference.'/');}
            if($suffix==='status/'&&$method==='POST'){try{$payments->reconcile((int)$order['id']);}catch(HttpError|ProviderError $error){$_SESSION['notice']='Payment confirmation is pending. Please check again.';}redirect('/checkout/complete/'.$reference.'/');}
            $intent=$payments->forOrder((int)$order['id']);if($suffix==='payment/'){if(!$intent||!$intent['provider_order_id'])throw new HttpError(422,'Start the payment first.');self::json(['key'=>$intent['key_id'],'order_id'=>$intent['provider_order_id'],'amount'=>(int)$intent['amount'],'currency'=>'INR','name'=>$this->store->name()]);return true;}
            $_SESSION['recent_order'][$this->store->id()]=str_replace('-','',$reference);
            $invoice=(new Billing($this->store))->forOrder((int)$order['id']);$charge=(new Courier($this->store))->get((int)$order['id']);$courierIntent=(new CourierPayments($this->store))->forOrder((int)$order['id']);$this->view('order-receipt',compact('order','intent','invoice','reference','charge','courierIntent'));return true;
        }return false;
    }
    public function admin(string $path,string $method): bool {
        $orders=new Orders($this->store);$payments=new Payments($this->store);$billing=new Billing($this->store);
        if($path==='/manage/orders/'){$records=$orders->all($_GET['channel']??null,trim((string)($_GET['q']??'')));$this->view('orders',compact('records'),true);return true;}
        if($path==='/manage/orders/new/'){
            if($method==='POST'){$order=$orders->staff($_POST,$this->actor());redirect('/manage/orders/'.$order['id'].'/');}
            $token=bin2hex(random_bytes(16));$_SESSION['staff_tokens'][$token]=time();$_SESSION['staff_tokens']=array_slice($_SESSION['staff_tokens'],-30,null,true);$items=$this->store->items();$assignedMeals=[];foreach($this->store->db->rows('SELECT DISTINCT m.item_id,s.key FROM catalog_menuschedule m JOIN catalog_slot s ON s.id=m.slot_id AND s.tenant_id=m.tenant_id WHERE m.tenant_id=?',[$this->store->id()]) as $membership)$assignedMeals[$membership['item_id']][]=$membership['key'];foreach($items as $catalogItem)$assignedMeals[$catalogItem['id']]=(new Catalog($this->store))->meals($catalogItem);$zones=$this->store->db->rows('SELECT * FROM delivery_deliveryzone WHERE tenant_id=? AND active ORDER BY area_name',[$this->store->id()]);$conversation=null;if(!empty($_GET['conversation']))$conversation=$this->store->row('messaging_whatsappconversation',(int)$_GET['conversation']);$this->view('booking',compact('token','items','zones','conversation','assignedMeals'),true);return true;
        }
        if(preg_match('~^/manage/orders/(\d+)/(status/|confirm/|payment/|bill/|reconcile/|refund/)?$~',$path,$match)){
            $id=(int)$match[1];$order=$orders->get($id);$action=$match[2]??'';if($action==='payment/')$action='confirm/';
            if($action){if($method!=='POST')throw new HttpError(405,'Use the action form.');
                if($action==='status/')$orders->advance($id,(string)($_POST['status']??''),$this->actor(),(string)($_POST['note']??''),['name'=>$_POST['rider_name']??'','phone'=>$_POST['rider_phone']??'']);
                else{Settings::owner($this->user);match($action){'confirm/'=>$orders->confirm($id,$this->actor(),(string)($_POST['reference']??''),!empty($_POST['received'])),'bill/'=>$billing->issue($id),'reconcile/'=>$payments->reconcile($id),'refund/'=>$payments->refund($id,(string)($_POST['reason']??''),$this->actor()),default=>null};}
                redirect('/manage/orders/'.$id.'/');
            }
            $intent=$payments->forOrder($id);$invoice=$billing->forOrder($id);$events=$this->store->db->rows('SELECT * FROM orders_orderevent WHERE tenant_id=? AND order_id=? ORDER BY at,id',[$this->store->id(),$id]);$customer=$this->store->row('orders_customer',$order['customer_id']);$charge=(new Courier($this->store))->get($id);$this->view('order-detail',compact('order','intent','invoice','events','customer','charge'),true);return true;
        }
        if(preg_match('~^/(?:manage/bills|billing/invoices)/(\d+)/download/$~',$path,$match)){$invoice=$billing->get((int)$match[1]);header('Content-Type: application/pdf');header('Content-Disposition: attachment; filename="'.InvoicePdf::filename($invoice['buyer']['order_no']??$invoice['number']).'"');echo InvoicePdf::invoice($invoice,$billing->paymentState($invoice));return true;}
        if(preg_match('~^/(?:manage/bills|billing/invoices)/(\d+)/$~',$path,$match)){$this->bill($billing->get((int)$match[1]));return true;}
        if($path==='/manage/settings/media-backup/'){Settings::owner($this->user);if($method!=='POST')throw new HttpError(405,'Use the download button.');(new Backup($this->store))->download();return true;}
        if(in_array($path,['/manage/billing-settings/','/manage/billing/'],true)){
            Settings::owner($this->user);$profile=$this->store->profile();$form_error='';if($method==='POST'){try{(new Settings($this->store))->profile($_POST);$_SESSION['notice']='Billing settings saved. Issued bills remain unchanged.';redirect($path);}catch(HttpError|\InvalidArgumentException $error){if($error instanceof HttpError&&$error->status!==422)throw $error;http_response_code(422);$form_error=$error->getMessage();$profile=array_replace($profile,$_POST);foreach(['prices_include_tax','round_total','delivery_fee_taxable'] as $field)$profile[$field]=!empty($_POST[$field]);}}$this->view('billing-settings',compact('profile','form_error'),true);return true;
        }
        if($path==='/manage/checkout-settings/'){
            Settings::owner($this->user);if($method==='POST'){(new Settings($this->store))->checkout($_POST);$_SESSION['notice']='Checkout settings saved.';redirect($path);}$settings=$this->store->config['checkout_settings'];$this->view('checkout-settings',compact('settings'),true);return true;
        }
        if($path==='/manage/payments/razorpay/'){
            Settings::owner($this->user);$mode=(string)($_GET['mode']??'test');if(!in_array($mode,['test','live'],true))throw new HttpError(422,'Choose test or live mode.');if($method==='POST'){if($mode==='live'&&empty($_POST['live_confirm']))throw new HttpError(422,'Confirm that live mode collects real payments.');$payments->saveConnection($mode,$_POST);$_SESSION['notice']='Payment settings saved.';redirect($path.'?mode='.$mode);}$connection=$this->store->db->one('SELECT mode,enabled,key_id FROM payments_razorpayconnection WHERE tenant_id=? AND mode=?',[$this->store->id(),$mode])??['mode'=>$mode,'enabled'=>false,'key_id'=>''];$this->view('razorpay-settings',compact('connection','mode'),true);return true;
        }
        if(preg_match('~^/manage/whatsapp/messages/(\d+)/media/$~',$path,$attachment)){Attachment::serve($this->store,(int)$attachment[1]);return true;}
        if($path==='/manage/whatsapp/settings/'){
            Settings::owner($this->user);$messaging=new Messaging($this->store);if($method==='POST'){$messaging->saveSettings($_POST);$_SESSION['notice']='WhatsApp settings saved.';redirect($path);}$secrets=$messaging->secrets();$integration=array_intersect_key($secrets,array_flip(['wa_provider','wa_phone_number_id','wa_waba_id','n8n_send_url','n8n_receive_url']));unset($secrets);$this->view('whatsapp-settings',compact('integration'),true);return true;
        }
        if($path==='/manage/whatsapp/'||preg_match('~^/manage/whatsapp/(\d+)/(reply/|read/)?$~',$path,$match)){
            $selected=isset($match[1])?(int)$match[1]:null;$conversation=$selected?$this->store->row('messaging_whatsappconversation',$selected):null;
            if($method==='POST'&&$conversation){if(($match[2]??'')==='reply/')(new Messaging($this->store))->reply($selected,(string)($_POST['body']??''),(string)($_POST['token']??''),$this->actor());elseif(($match[2]??'')==='read/')$this->store->update('messaging_whatsappconversation',$selected,['unread_count'=>0]);else throw new HttpError(405,'Use a conversation action.');redirect('/manage/whatsapp/'.$selected.'/');}
            $query=mb_substr(trim((string)($_GET['q']??'')),0,100);$args=[$this->store->id()];$filter='';if($query){$filter=' AND (display_name ILIKE ? OR phone ILIKE ?)';array_push($args,'%'.$query.'%','%'.$query.'%');}
            $contact_total=(int)$this->store->db->one('SELECT COUNT(*) AS n FROM messaging_whatsappconversation WHERE tenant_id=?'.$filter,$args)['n'];$contact_pages=max(1,(int)ceil($contact_total/30));$contact_page=max(1,min((int)($_GET['contacts_page']??1),$contact_pages));$message_page=max(1,(int)($_GET['page']??1));
            $conversations=$this->store->db->rows('SELECT * FROM messaging_whatsappconversation WHERE tenant_id=?'.$filter.' ORDER BY last_message_at DESC,id DESC LIMIT 30 OFFSET '.(($contact_page-1)*30),$args);
            $unread_total=(int)$this->store->db->one('SELECT COALESCE(SUM(unread_count),0) AS n FROM messaging_whatsappconversation WHERE tenant_id=?',[$this->store->id()])['n'];
            $secrets=(new Messaging($this->store))->secrets();$has_connection=!empty($secrets['wa_phone_number_id']);$reply_ready=getenv('MESSAGING_ENABLED')==='1'&&(($secrets['wa_provider']==='n8n'&&!empty($secrets['n8n_send_url']))||($secrets['wa_provider']==='meta_cloud'&&!empty($secrets['wa_token_enc'])&&$has_connection));unset($secrets);$messages=$selected?$this->store->db->rows('SELECT * FROM messaging_whatsappmessage WHERE tenant_id=? AND conversation_id=? ORDER BY occurred_at DESC,id DESC LIMIT 50 OFFSET '.(($message_page-1)*50),[$this->store->id(),$selected]):[];$message_total=$selected?(int)$this->store->db->one('SELECT COUNT(*) AS n FROM messaging_whatsappmessage WHERE tenant_id=? AND conversation_id=?',[$this->store->id(),$selected])['n']:0;$messages=array_reverse($messages);$token=bin2hex(random_bytes(16));$_SESSION['reply_tokens'][$token]=time();$_SESSION['reply_tokens']=array_slice($_SESSION['reply_tokens'],-30,null,true);$this->view('inbox',compact('conversations','conversation','messages','token','query','unread_total','has_connection','reply_ready','contact_page','contact_pages','message_page','message_total'),true);return true;
        }
        return false;
    }
    private function bill(array $invoice,string $receipt_back='',string $receipt_download=''): void {$store=$this->store;require ANNAM_ROOT.'/views/bill.php';}
}
