<?php
declare(strict_types=1);
namespace Annam;

final class Resources {
    public const DEFINITIONS = [
        'dishes' => ['table' => 'catalog_menuitem', 'title' => 'Dishes & products', 'fields' => [
            'name' => 'Name|text', 'fulfilment' => 'Type|fulfilment', 'category_id' => 'Category|category',
            'price' => 'Price (₹)|price', 'weight'=>'Verified pack size|optional_text','admin_notes'=>'Internal review notes|textarea','in_stock'=>'In stock|bool', 'description' => 'Description|textarea', 'active' => 'On sale|bool',
            'is_veg' => 'Vegetarian|bool', 'sort' => 'Display order|int'],
            'defaults' => ['retailer_id' => null, 'tax_rate' => null, 'sac' => '', 'tags' => '[]', 'image' => '']],
        'categories' => ['table' => 'catalog_menucategory', 'title' => 'Categories', 'fields' => [
            'name' => 'Name|text', 'slug' => 'URL name|slug', 'description' => 'Description|textarea',
            'order_separately'=>'Order separately|bool', 'active' => 'Show category|bool', 'sort' => 'Display order|int'], 'defaults' => ['parent_id' => null, 'image' => '']],
        'zones' => ['table' => 'delivery_deliveryzone', 'title' => 'Delivery areas', 'fields' => [
            'area_name' => 'Area name|text', 'pincode' => 'Pincode|pincode', 'delivery_fee' => 'Delivery charge (₹)|price',
            'min_order' => 'Minimum food value (₹)|price', 'slot_keys' => 'Meals served|slots', 'active' => 'Delivering|bool'], 'defaults' => []],
        'slots' => ['table' => 'catalog_slot', 'title' => 'Meal times', 'fields' => [
            'label' => 'Meal name|text', 'key' => 'Meal key|slug', 'order_cutoff' => 'Orders close|time','order_opens_at'=>'Orders open at|time','order_days_before'=>'Days before delivery ordering opens|int',
            'delivery_from' => 'Delivery starts|optional_time', 'delivery_to' => 'Delivery ends|optional_time',
            'sort' => 'Display order|int', 'active' => 'Available|bool'], 'defaults' => []],
        'banners' => ['table' => 'content_banner', 'title' => 'Offer banners', 'fields' => [
            'title' => 'Heading|text', 'subtitle' => 'Message|optional_text', 'link' => 'Button link|link',
            'sort' => 'Display order|int', 'active' => 'Show banner|bool'], 'defaults' => ['image' => '']],
        'pages' => ['table' => 'content_page', 'title' => 'Website pages', 'fields' => [
            'title' => 'Title|text', 'slug' => 'URL name|slug', 'body_md' => 'Content|textarea',
            'seo_description' => 'Search description|optional_text', 'published' => 'Publish page|bool',
            'show_in_nav' => 'Show in navigation|bool', 'sort' => 'Display order|int'], 'defaults' => []],
    ];
    public function __construct(private Store $store) {}
    public static function definition(string $key): array { return self::DEFINITIONS[$key] ?? throw new HttpError(404, 'Page not found.'); }
    public function list(string $key): array {
        $spec = self::definition($key);
        $order = match ($key) { 'zones' => 'pincode,area_name', 'slots' => 'sort,key', 'pages', 'banners' => 'sort,title', 'dishes' => 'sort,sort_priority DESC,name', default => 'sort,name' };
        return $this->store->db->rows('SELECT * FROM ' . $spec['table'] . ' WHERE tenant_id=?' . ($key==='slots'?" AND key NOT IN ('snack','snacks')":'') . ' ORDER BY ' . $order . ',id', [$this->store->id()]);
    }
    public function get(string $key, int $id): array {
        $spec = self::definition($key);
        return $this->store->db->one('SELECT * FROM ' . $spec['table'] . ' WHERE tenant_id=? AND id=?', [$this->store->id(), $id]) ?? throw new HttpError(404, 'Record not found.');
    }
    public function save(string $key, ?int $id, array $input, array $files = []): int {
        if($key==='categories'&&!empty($input['subcategories_present']))return $this->store->db->transaction(function()use($key,$id,$input,$files){$this->store->lock();$saved=$this->saveRecord($key,$id,$input,$files);(new CategoryTree($this->store))->setChildren($saved,$input['subcategories']??[]);return $saved;});
        if($key==='dishes'&&(array_key_exists('sort',$input)||!empty($input['menu_date'])))return $this->store->db->transaction(function()use($key,$id,$input,$files){
            $this->store->lock();$previous=$id?$this->get($key,$id):[];$stock=null;if(!empty($input['menu_date'])&&!empty($input['menu_slot_id'])&&($input['fulfilment']??$previous['fulfilment']??'')==='scheduled'){$stock=!empty($input['in_stock']);$input['in_stock']=$previous['in_stock']??true;}$saved=$this->saveRecord($key,$id,$input,$files);if($stock!==null)(new Inventory($this->store))->setMealStock($saved,(string)$input['menu_date'],(int)$input['menu_slot_id'],$stock);
            if(array_key_exists('sort',$input))(new DisplayOrder($this->store))->move($saved,(int)$input['sort'],isset($input['display_group'])?(string)$input['display_group']:null,$previous,$input);return $saved;
        });
        return $this->saveRecord($key,$id,$input,$files);
    }
    public function zoneAreas(?int $id): array {
        if (!$id) return [];
        $record = $this->get('zones', $id);
        return $this->store->db->rows('SELECT * FROM delivery_deliveryzone WHERE tenant_id=? AND pincode=? ORDER BY area_name,id', [$this->store->id(), $record['pincode']]);
    }
    public function saveZoneGroup(?int $id, array $input): void {
        $this->store->db->transaction(function() use ($id, $input) {
            $this->store->lock();
            $pincode = $input['pincode'] ?? '';
            if (!is_string($pincode) || !preg_match('/^[1-9][0-9]{5}$/D', $pincode)) throw new HttpError(422, 'Enter a six-digit pincode.');
            $areas = $input['areas'] ?? null;
            if (!is_array($areas) || count($areas)<1 || count($areas)>100) throw new HttpError(422, 'Add between 1 and 100 areas.');
            $allowed = array_column($this->zoneAreas($id), null, 'id');
            $names=[]; $ids=[];
            foreach ($areas as $area) {
                if (!is_array($area)) throw new HttpError(422, 'Invalid area row.');
                $name=$area['area_name']??'';
                if (!is_string($name) || trim($name)==='' || mb_strlen(trim($name))>120) throw new HttpError(422, 'Enter an area name up to 120 characters.');
                $name=mb_strtolower(trim($name));
                if (isset($names[$name])) throw new HttpError(422, 'Use a different name for each area.');
                $names[$name]=true;
                $rowId=$area['id']??'';
                if (!is_scalar($rowId) || ($rowId!=='' && (!ctype_digit((string)$rowId) || !isset($allowed[(int)$rowId]) || isset($ids[(int)$rowId])))) throw new HttpError(422, 'This area does not belong to this pincode. Reload and try again.');
                if ($rowId!=='') $ids[(int)$rowId]=true;
                foreach (['delivery_fee','min_order'] as $field) {
                    if (!isset($area[$field]) || !is_scalar($area[$field])) throw new HttpError(422, 'Enter a valid charge and minimum order.');
                    try { $amount=Money::parse((string)$area[$field]); } catch (\InvalidArgumentException $error) { throw new HttpError(422, 'Enter a valid non-negative charge and minimum order.'); }
                    if ($amount<0 || $amount>($field==='delivery_fee'?9999999:99999999)) throw new HttpError(422, 'Enter an amount within the permitted range.');
                }
            }
            foreach ($this->store->db->rows('SELECT id,area_name FROM delivery_deliveryzone WHERE tenant_id=? AND pincode=?',[$this->store->id(),$pincode]) as $row) {
                if (!isset($ids[(int)$row['id']]) && isset($names[mb_strtolower(trim($row['area_name']))])) throw new HttpError(422, 'An area with this name already exists for this pincode. Edit its existing entry.');
            }
            try {
                foreach ($areas as $area) { if(empty($area['slot_keys']))$area['slot_keys']=['breakfast','lunch','dinner','snacks']; $this->saveRecord('zones', !empty($area['id'])?(int)$area['id']:null, ['pincode'=>$pincode]+$area); }
            } catch (\PDOException $error) {
                if (in_array((string)$error->getCode(), ['23505','23000'], true)) throw new HttpError(422, 'An area with this name already exists. Check the names and save again.');
                throw $error;
            }
        });
    }
    private function saveRecord(string $key, ?int $id, array $input, array $files = []): int {
        if($key==='slots'&&in_array(strtolower(trim((string)($input['key']??''))),['snack','snacks'],true))throw new HttpError(422,'Snacks are shop products, not a meal time.');
        $spec = self::definition($key);
        $existing = $id ? $this->get($key, $id) : [];
        if($key==='categories'&&$id&&!array_key_exists('order_separately',$input))$input['order_separately']=$existing['order_separately']??false;
        $values = [];
        foreach ($spec['fields'] as $field => $definition) {
            [$label, $type] = explode('|', $definition);
            $raw = $input[$field] ?? (in_array($field,['weight','admin_notes','sort'],true)?($existing[$field]??''):($field==='in_stock'?($id?($existing['in_stock']??true):true):($field==='order_opens_at'?'00:00:00':($field==='order_days_before'?'1':''))));
            if ($type !== 'slots' && !is_scalar($raw)) throw new HttpError(422, 'Invalid ' . $label . '.');
            $raw = is_string($raw) ? trim($raw) : $raw;
            $value = match ($type) {
                'bool' => !empty($raw),
                'price' => Money::decimal(Money::parse((string)$raw)),
                'category' => $raw === '' ? null : (int)$raw,
                'int' => filter_var($raw === '' ? '0' : $raw, FILTER_VALIDATE_INT),
                'slots' => json_encode($this->slotKeys($raw), JSON_THROW_ON_ERROR),
                default => (string)$raw,
            };
            if ($type === 'text' && ($value === '' || strlen($value) > 140)) throw new HttpError(422, $label . ' is required (up to 140 characters).');
            if ($type === 'slug' && !preg_match('/^[a-z0-9]+(?:-[a-z0-9]+)*$/D', $value)) throw new HttpError(422, 'Use lowercase letters, numbers and hyphens for ' . $label . '.');
            if ($type === 'pincode' && !preg_match('/^[1-9][0-9]{5}$/D', $value)) throw new HttpError(422, 'Enter an exact six-digit pincode.');
            if ($type === 'int' && ($value === false || $value < 0 || $value > 32767)) throw new HttpError(422, 'Enter a whole number between 0 and 32767.');
            if ($type === 'price' && Money::parse($value) > 99999999) throw new HttpError(422, 'Amount is too large.');
            if ($type === 'fulfilment' && !in_array($value, ['scheduled', 'courier'], true)) throw new HttpError(422, 'Choose Meals or Other items.');
            if ($type === 'link' && $value !== '' && !preg_match('~^(?:/(?!/)[^\\\\]*|https://[^\s]+)$~D', $value)) throw new HttpError(422, 'Use a local website path or an HTTPS link.');
            if ($type === 'time' || $type === 'optional_time') {
                if ($type === 'optional_time' && $value === '') $value = null;
                elseif (!preg_match('/^(?:[01][0-9]|2[0-3]):[0-5][0-9](?::[0-5][0-9])?$/D', $value)) throw new HttpError(422, 'Enter a valid ' . $label . '.');
            }
            if ($type === 'category' && $value !== null && !$this->store->db->one('SELECT id FROM catalog_menucategory WHERE tenant_id=? AND id=?', [$this->store->id(), $value])) throw new HttpError(422, 'Choose a category from this store.');
            if (is_string($value) && strlen($value) > ($type === 'textarea' ? 50000 : 300)) throw new HttpError(422, $label . ' is too long.');
            $values[$field] = $value;
        }
        if (array_key_exists('image', $spec['defaults']) && ($files['image']['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_NO_FILE) {
            $values['image'] = self::upload($files['image'], match ($key) { 'categories' => 'categories', 'banners' => 'banners', default => 'menu' }, $this->store);
        }
        if(isset($values['weight'])&&strlen($values['weight'])>100)throw new HttpError(422,'Pack size must be at most 100 characters.');
        if ($key === 'pages') $values['updated_at'] = date('c');
        if($key==='dishes'){
            $tags=$existing?json_decode($existing['tags'],true,64,JSON_THROW_ON_ERROR):[];$tags=array_values(array_filter($tags,fn($tag)=>$tag!=='featured'));if(!empty($input['featured']))$tags[]='featured';$values['tags']=json_encode($tags,JSON_THROW_ON_ERROR);
        }
        if ($id) {
            $sets = implode(',', array_map(fn($field) => '"' . $field . '"=?', array_keys($values)));
            $this->store->db->rows('UPDATE ' . $spec['table'] . ' SET ' . $sets . ' WHERE tenant_id=? AND id=?', [...array_values($values), $this->store->id(), $id]);
            return $id;
        }
        $values = ['tenant_id' => $this->store->id(), ...$spec['defaults'], ...$values];
        $columns = implode(',', array_map(fn($field) => '"' . $field . '"', array_keys($values)));
        $row = $this->store->db->one('INSERT INTO ' . $spec['table'] . '(' . $columns . ') VALUES(' . implode(',', array_fill(0, count($values), '?')) . ') RETURNING id', array_values($values));
        return (int)$row['id'];
    }
    private function slotKeys(mixed $value): array {
        if (!is_array($value)) $value = [];
        $keys = array_values(array_unique(array_map('strval', $value)));
        foreach ($keys as $key) if (!in_array($key, ['breakfast', 'lunch', 'dinner', 'snacks'], true)) throw new HttpError(422, 'Choose valid meals.');
        if (!$keys) throw new HttpError(422, 'Select at least one meal for this delivery area.');
        return $keys;
    }
    public function toggle(string $key, int $id, ?string $requested=null): void {
        $spec = self::definition($key); $this->get($key, $id);
        $field = $key === 'pages' ? 'published' : 'active';
        if($requested!==null){if($key!=='categories'||!in_array($requested,['active','order_separately'],true))throw new HttpError(422,'Choose a valid category switch.');$field=$requested;}
        $this->store->db->rows('UPDATE ' . $spec['table'] . ' SET ' . $field . '=NOT ' . $field . ' WHERE tenant_id=? AND id=?', [$this->store->id(), $id]);
    }
    public function deleteCategory(int $id):void {
        $this->store->db->transaction(function()use($id){
            $this->store->lock();$this->get('categories',$id);
            $this->store->db->rows('UPDATE catalog_menuitem SET category_id=NULL WHERE tenant_id=? AND category_id=?',[$this->store->id(),$id]);
            $this->store->db->rows('UPDATE catalog_menucategory SET parent_id=NULL WHERE tenant_id=? AND parent_id=?',[$this->store->id(),$id]);
            foreach($this->store->db->rows('SELECT id,tags FROM catalog_menuitem WHERE tenant_id=?',[$this->store->id()]) as $item){$tags=json_decode($item['tags'],true)?:[];$kept=array_values(array_filter($tags,fn($tag)=>$tag!=='category:'.$id));if($tags!==$kept)$this->store->db->rows('UPDATE catalog_menuitem SET tags=? WHERE tenant_id=? AND id=?',[json_encode($kept),$this->store->id(),$item['id']]);}
            $this->store->db->rows('DELETE FROM catalog_menucategory WHERE tenant_id=? AND id=?',[$this->store->id(),$id]);
        });
    }
    public function removeFromSale(string $key, int $id): void {
        $spec = self::definition($key); $this->get($key, $id);
        $field = $key === 'pages' ? 'published' : 'active';
        // Archive rather than deleting products referenced by old orders or menus.
        $this->store->db->rows('UPDATE ' . $spec['table'] . ' SET ' . $field . '=FALSE WHERE tenant_id=? AND id=?', [$this->store->id(), $id]);
    }
    public static function upload(array $file, string $folder, Store $store): string {
        if ($file['error'] !== UPLOAD_ERR_OK || $file['size'] > 5 * 1024 * 1024 || !is_uploaded_file($file['tmp_name'])) throw new HttpError(422, 'Choose an image smaller than 5 MB.');
        $size = getimagesize($file['tmp_name']);
        $extension = $size ? ([IMAGETYPE_JPEG => '.jpg', IMAGETYPE_PNG => '.png', IMAGETYPE_WEBP => '.webp'][$size[2]] ?? null) : null;
        if (!$extension || $size[0] * $size[1] > 25000000) throw new HttpError(422, 'Choose a JPG, PNG or WebP image up to 25 megapixels.');
        $root = getenv('MEDIA_ROOT') ?: 'public/media';
        if (!str_starts_with($root, '/')) $root = ANNAM_ROOT . '/' . $root;
        $relative = $folder . '/' . $store->id() . '/' . bin2hex(random_bytes(20)) . $extension;
        if (!is_dir(dirname($root . '/' . $relative)) && !mkdir(dirname($root . '/' . $relative), 0750, true)) throw new \RuntimeException('Cannot create media folder.');
        if (!move_uploaded_file($file['tmp_name'], $root . '/' . $relative)) throw new \RuntimeException('Cannot save uploaded image.');
        try { if(!Media::preserve($store,$relative))throw new \RuntimeException('Cannot preserve uploaded photo.'); }
        catch(\Throwable $error){unlink($root.'/'.$relative);throw $error;}
        return $relative;
    }
}
