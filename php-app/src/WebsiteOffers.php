<?php
declare(strict_types=1);
namespace Annam;

final class WebsiteOffers {
    private ?array $activeOffers=null;
    private ?array $categories=null;
    private Catalog $catalog;
    private static ?\WeakMap $ready=null;

    public function __construct(private Store $store) {
        $this->catalog=new Catalog($store);
    }

    public static function ensure(Database $db):void {
        self::$ready??=new \WeakMap();
        if(isset(self::$ready[$db]))return;
        $exists=$db->isSqlite()
            ? $db->one("SELECT name FROM sqlite_master WHERE type='table' AND name='php_website_offer'")!==null
            : $db->one("SELECT to_regclass('public.php_website_offer') AS name")['name']!==null;
        if(!$exists)$db->transaction(function()use($db){
            if(!$db->isSqlite())$db->one("SELECT pg_advisory_xact_lock(hashtext('annam-website-offers'))");
            $id=$db->isSqlite()?'INTEGER PRIMARY KEY AUTOINCREMENT':'bigserial PRIMARY KEY';
            $db->rows("CREATE TABLE IF NOT EXISTS php_website_offer(
                id $id, tenant_id bigint NOT NULL REFERENCES tenancy_tenant(id) ON DELETE CASCADE,
                name varchar(100) NOT NULL, kind varchar(7) NOT NULL, value_minor integer NOT NULL,
                starts_on date NOT NULL, ends_on date NOT NULL, active boolean NOT NULL,
                products text NOT NULL, categories text NOT NULL,
                CHECK(ends_on >= starts_on),
                CHECK(value_minor BETWEEN 1 AND 99999999 AND (kind='fixed' OR (kind='percent' AND value_minor<=10000)))
            )");
            $db->rows('CREATE INDEX IF NOT EXISTS php_website_offer_store ON php_website_offer(tenant_id,active,starts_on,ends_on)');
        });
        self::$ready[$db]=true;
    }

    public function all():array {
        self::ensure($this->store->db);
        return $this->store->db->rows('SELECT * FROM php_website_offer WHERE tenant_id=? ORDER BY starts_on DESC,id DESC',[$this->store->id()]);
    }

    public function get(int $id):array {
        self::ensure($this->store->db);
        return Store::json($this->store->row('php_website_offer',$id),['products','categories']);
    }

    public function save(?int $id,array $input):int {
        self::ensure($this->store->db);
        $name=trim($this->text($input,'name'));
        $kind=$this->text($input,'kind');
        $value=Money::parse(trim($this->text($input,'value')));
        $starts=Store::date($this->text($input,'starts_on'));
        $ends=Store::date($this->text($input,'ends_on'));
        if(mb_strlen($name)>100)throw new HttpError(422,'Use a name of up to 100 characters.');
        if(!in_array($kind,['percent','fixed'],true)||$value<1||$value>99999999||($kind==='percent'&&$value>10000))throw new HttpError(422,'Enter a positive rupee amount or a percentage up to 100%.');
        if($ends<$starts)throw new HttpError(422,'The end date must be on or after the start date.');
        return $this->store->db->transaction(function()use($id,$input,$name,$kind,$value,$starts,$ends){
            $this->store->lock();
            $products=$this->targets($input['products']??[],'catalog_menuitem');
            $categories=$this->targets($input['categories']??[],'catalog_menucategory');
            if(!$products&&!$categories)throw new HttpError(422,'Choose one or more products or categories.');
            $existing=$id!==null?$this->get($id):null;
            $label=$name!==''?$name:($existing['name']??$this->targetLabel($products,$categories));
            $active=array_key_exists('active',$input)?$input['active']==='1':($existing['active']??true);
            $record=['name'=>$label,'kind'=>$kind,'value_minor'=>$value,'starts_on'=>$starts,'ends_on'=>$ends,
                     'active'=>(bool)$active,'products'=>json_encode($products),'categories'=>json_encode($categories)];
            if($id!==null){
                $this->store->update('php_website_offer',$id,$record);
            }else $id=(int)$this->store->insert('php_website_offer',$record)['id'];
            $this->activeOffers=null;
            return $id;
        });
    }

    public function setActive(int $id,bool $active):void {
        self::ensure($this->store->db);
        $this->store->db->transaction(function()use($id,$active){
            $this->store->lock();
            $this->get($id);
            $this->store->update('php_website_offer',$id,['active'=>$active]);
        });
        $this->activeOffers=null;
    }

    private function targetLabel(array $products,array $categories):string {
        if(count($products)+count($categories)===1){
            $table=$products?'catalog_menuitem':'catalog_menucategory';
            $id=$products[0]??$categories[0];
            $row=$this->store->db->one("SELECT name FROM $table WHERE id=? AND tenant_id=?",[$id,$this->store->id()]);
            return mb_substr($row['name'],0,100);
        }
        if($products&&$categories)return 'Selected products and categories';
        return $products?'Selected products':'Selected categories';
    }

    private function text(array $input,string $field):string {
        $value=$input[$field]??'';
        if(!is_string($value))throw new HttpError(422,'Enter valid offer details.');
        return $value;
    }

    private function targets(mixed $raw,string $table):array {
        if(!is_array($raw)||count($raw)>1000)throw new HttpError(422,'Choose valid products and categories from this store.');
        $ids=[];
        foreach($raw as $value){
            $id=filter_var($value,FILTER_VALIDATE_INT,['options'=>['min_range'=>1]]);
            if(!$id)throw new HttpError(422,'Choose valid products and categories from this store.');
            $ids[$id]=$id;
        }
        if($ids){
            $placeholders=implode(',',array_fill(0,count($ids),'?'));
            $rows=$this->store->db->rows("SELECT id FROM $table WHERE tenant_id=? AND id IN ($placeholders)",[$this->store->id(),...array_values($ids)]);
            if(count($rows)!==count($ids))throw new HttpError(422,'Choose valid products and categories from this store.');
        }
        return array_values($ids);
    }

    private function active():array {
        if($this->activeOffers===null){
            self::ensure($this->store->db);
            $today=date('Y-m-d');
            $rows=$this->store->db->rows('SELECT * FROM php_website_offer WHERE tenant_id=? AND active AND starts_on<=? AND ends_on>=? ORDER BY id',[$this->store->id(),$today,$today]);
            $this->activeOffers=array_map(fn($row)=>Store::json($row,['products','categories']),$rows);
        }
        return $this->activeOffers;
    }

    private function matchesCategory(array $ids,array $item,string $meal):bool {
        if(!$ids)return false;
        $this->categories??=array_column($this->store->categories(),null,'id');
        foreach($ids as $id){
            $category=$this->categories[$id]??null;
            if(!$category)continue;
            if(isset(Catalog::MEALS[$category['slug']])){
                if($meal===$category['slug']&&$item['fulfilment']==='scheduled')return true;
            }elseif($this->catalog->contains($category,$item))return true;
        }
        return false;
    }

    public function match(array $item,int $unit,string $meal=''):?array {
        $best=null;
        foreach($this->active() as $offer){
            if(!in_array((int)$item['id'],$offer['products'],true)&&!$this->matchesCategory($offer['categories'],$item,$meal))continue;
            $percent=$offer['kind']==='percent';
            $value=(int)$offer['value_minor'];
            $saving=min($unit,$percent?Money::ratio($unit*$value,10000):$value);
            if($saving>($best['unit_saving']??0)){
                $best=['name'=>$offer['name'],'kind'=>$offer['kind'],'value'=>Money::decimal($percent?$value:$saving),
                       'starts_on'=>$offer['starts_on'],'ends_on'=>$offer['ends_on'],'unit_saving'=>$saving];
            }
        }
        return $best;
    }

    public static function label(array $offer):string {
        return $offer['kind']==='percent' ? rtrim(rtrim($offer['value'],'0'),'.').'% off' : money($offer['value']).' off each';
    }
}
