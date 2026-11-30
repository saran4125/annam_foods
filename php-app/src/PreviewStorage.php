<?php
declare(strict_types=1);
namespace Annam;

/** Limits preview seed/media commands to their explicitly configured test store. */
final class PreviewStorage {
    public static function assertConfigured(): void {
        $root=getenv('PREVIEW_DATA_ROOT')?:'/tmp/annam-php-preview';
        if(getenv('APP_ENV')!=='preview'||getenv('PAYMENTS_ENABLED')!=='0'||getenv('MESSAGING_ENABLED')!=='0'||!in_array($root,['/tmp/annam-php-preview','/var/data/annam-php-preview'],true))throw new \RuntimeException('Only the provider-disabled PHP preview is supported.');
        if((getenv('PHP_PREVIEW_DATABASE')?:'sqlite')==='postgres'){
            $name=getenv('POSTGRES_DB')?:'';
            if(!preg_match('/^annam_php_test(?:_[a-z0-9]+)*$/D',$name)||!str_starts_with(getenv('DATABASE_DSN')?:'','pgsql:')||!preg_match('/(?:^|;)dbname='.preg_quote($name,'/').'(?:;|$)/',getenv('DATABASE_DSN')?:''))throw new \RuntimeException('A separate annam_php_test PostgreSQL database is required.');
        }elseif((getenv('PHP_PREVIEW_DATABASE')?:'sqlite')!=='sqlite'||getenv('DATABASE_DSN')!=='sqlite:'.$root.'/annam.sqlite')throw new \RuntimeException('Unexpected PHP preview database configuration.');
    }
}
