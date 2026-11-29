<?php
declare(strict_types=1);
namespace Annam;
final class Media {
    public static function ensure(Database $db): void {
        $db->rows($db->isSqlite()
            ? 'CREATE TABLE IF NOT EXISTS content_publicimagebackup(id INTEGER PRIMARY KEY AUTOINCREMENT,tenant_id INTEGER NOT NULL REFERENCES tenancy_tenant(id),name VARCHAR(500) NOT NULL,data BLOB NOT NULL,created_at TEXT NOT NULL,UNIQUE(tenant_id,name))'
            : 'CREATE TABLE IF NOT EXISTS content_publicimagebackup(id bigserial PRIMARY KEY,tenant_id bigint NOT NULL REFERENCES tenancy_tenant(id),name varchar(500) NOT NULL,data bytea NOT NULL,created_at timestamptz NOT NULL,UNIQUE(tenant_id,name))');
    }
    public static function preserve(Store $store, string $relative): bool {
        if (!self::relative($relative) || !preg_match('~^(menu|categories|banners|brand|catalog|site|imported)/~', $relative)) return false;
        if ($store->db->one('SELECT id FROM content_publicimagebackup WHERE tenant_id=? AND name=?',[$store->id(),$relative])) return true;
        $file=self::file($relative); if (!$file || filesize($file)>10485760 || !@getimagesize($file)) return false;
        $bytes=file_get_contents($file);
        $expr=$store->db->isSqlite()?'CAST(? AS BLOB)':"decode(?, 'hex')";
        $store->db->rows('INSERT INTO content_publicimagebackup(tenant_id,name,data,created_at) VALUES(?,?,' . $expr . ',?) ON CONFLICT(tenant_id,name) DO NOTHING',[$store->id(),$relative,$store->db->isSqlite()?$bytes:bin2hex($bytes),date('c')]);
        return true;
    }
    public static function recover(Store $store, string $relative): bool {
        if (!self::relative($relative) || str_starts_with($relative,'website/')) return false;
        $row=$store->db->one('SELECT data FROM content_publicimagebackup WHERE tenant_id=? AND name=?',[$store->id(),$relative]);
        if (!$row) return false;
        $bytes=$row['data'];if(is_resource($bytes))$bytes=stream_get_contents($bytes);
        if(!is_string($bytes) || strlen($bytes)>10485760 || !@getimagesizefromstring($bytes))return false;
        $path=self::root().'/'.$relative;
        if(!is_dir(dirname($path))&&!mkdir(dirname($path),0750,true))throw new \RuntimeException('Cannot restore photo directory.');
        if(!is_file($path)&&file_put_contents($path,$bytes,LOCK_EX)===false)throw new \RuntimeException('Cannot restore product photo.');
        return true;
    }
    public static function root(): string {$root=getenv('MEDIA_ROOT')?:'public/media';return str_starts_with($root,'/')?$root:ANNAM_ROOT.'/'.$root;}
    public static function relative(string $name): ?string {
        $name=rawurldecode($name);if(str_starts_with($name,'media/'))$name=substr($name,6);if(str_starts_with($name,'/media/'))$name=substr($name,7);
        if(!$name||str_starts_with($name,'/')||str_contains($name,'..')||str_contains($name,'\\')||preg_match('/[\x00-\x1f\x7f:?#]/',$name)||!preg_match('/\.(png|jpe?g|webp|gif|avif|ico)$/i',$name))return null;return $name;
    }
    public static function file(string $name): ?string {
        $relative=self::relative($name);if(!$relative)return null;$root=realpath(self::root());$path=realpath(self::root().'/'.$relative);return $root&&$path&&str_starts_with($path,$root.'/')&&is_file($path)?$path:null;
    }
    public static function restore(Store $store): array {
        self::ensure($store->db);
        $root=self::root();$restored=0;$missing=[];
        foreach(new \RecursiveIteratorIterator(new \RecursiveDirectoryIterator(ANNAM_ROOT.'/resources/public-files',\FilesystemIterator::SKIP_DOTS)) as $file){if(!$file->isFile()||$file->isLink())continue;$relative=substr($file->getPathname(),strlen(ANNAM_ROOT.'/resources/public-files/'));$dest=$root.'/'.$relative;if(!is_file($dest)){if(!is_dir(dirname($dest)))mkdir(dirname($dest),0750,true);if(!copy($file->getPathname(),$dest))throw new \RuntimeException('Cannot restore bundled media.');$restored++;}}
        foreach($store->db->rows('SELECT id,content_type,data FROM content_storefrontimage WHERE tenant_id=?',[$store->id()]) as $image){$ext=['image/jpeg'=>'jpg','image/png'=>'png','image/webp'=>'webp'][$image['content_type']]??null;if(!$ext)continue;$path=$root.'/website/'.$store->id().'/'.$image['id'].'.'.$ext;if(is_file($path))continue;$data=$image['data'];if(is_resource($data))$data=stream_get_contents($data);if(!is_string($data)||strlen($data)>5242880||!@getimagesizefromstring($data)){$missing[]=$image['id'];continue;}if(!is_dir(dirname($path)))mkdir(dirname($path),0750,true);if(file_put_contents($path,$data,LOCK_EX)===false)throw new \RuntimeException('Cannot restore website photo.');$restored++;}
        foreach ($store->db->rows('SELECT name FROM content_publicimagebackup WHERE tenant_id=?',[$store->id()]) as $row) if(!self::file($row['name'])&&self::recover($store,$row['name']))$restored++;
        foreach (['catalog_menuitem','catalog_menucategory','content_banner'] as $table) foreach($store->db->rows('SELECT image FROM '.$table." WHERE tenant_id=? AND image<>''",[$store->id()]) as $row) self::preserve($store,$row['image']);
        $logo=$store->config['theme']['logo_url']??'';if(str_starts_with($logo,'/media/'))self::preserve($store,substr($logo,7));
        return ['restored'=>$restored,'unrecoverable_images'=>$missing];
    }
    public static function asset(Store $store,string $id,bool $staff): void {
        $url='/platform/assets/'.$store->tenant['slug'].'/'.$id.'/';$published=$store->config['storefront_design']['published']['images']??[];
        if(!$staff&&!in_array($url,$published,true))throw new HttpError(404,'Image not found.');
        $image=$store->db->one('SELECT * FROM content_storefrontimage WHERE tenant_id=? AND id=?',[$store->id(),$id])??throw new HttpError(404,'Image not found.');$ext=['image/jpeg'=>'jpg','image/png'=>'png','image/webp'=>'webp'][$image['content_type']]??throw new HttpError(404,'Image unavailable.');
        $file=self::file('website/'.$store->id().'/'.$id.'.'.$ext);header('Content-Type: '.$image['content_type']);header('Cache-Control: '.($staff?'private, no-store':'public, max-age=3600'));if($file){header('Content-Length: '.filesize($file));readfile($file);}else{$data=$image['data'];if(is_resource($data))$data=stream_get_contents($data);header('Content-Length: '.strlen($data));echo $data;}
    }
    public static function serve(string $relative, ?Store $store=null): void {
        if(str_starts_with(rawurldecode($relative),'website/'))throw new HttpError(404,'Image not found.');$file=self::file($relative);if(!$file&&$store&&self::recover($store,$relative))$file=self::file($relative);$file=$file??throw new HttpError(404,'Image not found.');if(str_starts_with($file,(realpath(self::root().'/website')?:self::root().'/website').'/'))throw new HttpError(404,'Image not found.');$mime=(new \finfo(FILEINFO_MIME_TYPE))->file($file);if(!in_array($mime,['image/png','image/jpeg','image/webp','image/gif','image/avif','image/x-icon','image/vnd.microsoft.icon'],true))throw new HttpError(404,'Image unavailable.');header('Content-Type: '.$mime);header('Cache-Control: public, max-age=3600');header('Content-Length: '.filesize($file));readfile($file);
    }
}
