<?php
declare(strict_types=1);
namespace Annam;

/** Readable meal/date addresses, with the same server-side selection rules. */
final class CleanUrls {
    private const DAY='today|tomorrow|[0-9]{4}-[0-9]{2}-[0-9]{2}';
    private const MEAL='breakfast|lunch|dinner';
    public static function date(string $day):string {
        if($day==='today')return (new \DateTimeImmutable('today',new \DateTimeZone('Asia/Kolkata')))->format('Y-m-d');
        if($day==='tomorrow')return (new \DateTimeImmutable('tomorrow',new \DateTimeZone('Asia/Kolkata')))->format('Y-m-d');
        return Store::date($day);
    }
    private static function day(string $date):string {
        $date=Store::date($date);
        foreach(['today','tomorrow'] as $day)if(self::date($day)===$date)return $day;
        return $date;
    }
    /** Decode only list pages; stock, quantity, edit and save endpoints stay intact. */
    public static function decode(string $path):array {
        if(preg_match('~^/menu/('.self::DAY.')/('.self::MEAL.')/?$~D',$path,$m))return ['/menu/',['date'=>self::date($m[1]),'slot'=>$m[2]]];
        if(preg_match('~^/menu/('.self::DAY.')/?$~D',$path,$m))return ['/menu/',['date'=>self::date($m[1])]];
        if(preg_match('~^/manage/dishes/('.self::DAY.'|all)/('.self::MEAL.'|unassigned)/?$~D',$path,$m))return ['/manage/dishes/',['kind'=>'scheduled','date'=>$m[1]==='all'?'all':self::date($m[1]),'meal'=>$m[2]]];
        if(preg_match('~^/manage/dishes/shop/?$~D',$path))return ['/manage/dishes/',['kind'=>'courier']];
        return [$path,[]];
    }
    public static function url(string $path,array $params=[]):string {
        [$base,$selection]=self::decode($path);$params=array_replace($selection,$params);
        if($base==='/menu/'){
            $day=self::day((string)($params['date']??self::date('today')));$meal=(string)($params['slot']??'');
            if($meal!==''&&!isset(Catalog::MEALS[$meal]))throw new HttpError(404,'Meal not found.');
            $path='/menu/'.$day.'/'.($meal!==''?$meal.'/':'');unset($params['date'],$params['slot']);
        }elseif($base==='/manage/dishes/'){
            $kind=(string)($params['kind']??$params['type']??'scheduled');
            if($kind==='courier'){$path='/manage/dishes/shop/';unset($params['date'],$params['meal']);}
            else{$date=(string)($params['date']??self::date('today'));$day=$date==='all'?'all':self::day($date);$meal=(string)($params['meal']??'breakfast');if($meal==='')$meal='breakfast';if(!in_array($meal,['breakfast','lunch','dinner','unassigned'],true))throw new HttpError(404,'Meal not found.');$path='/manage/dishes/'.$day.'/'.$meal.'/';unset($params['date'],$params['meal']);}
            unset($params['kind'],$params['type']);
        }
        $params=array_filter($params,fn($value)=>$value!==''&&$value!==null);
        if(isset($params['page'])&&(string)$params['page']==='1')unset($params['page']);
        return $path.($params?'?'.http_build_query($params):'');
    }
    public static function link(string $href,string $currentPath):string {
        if(!str_starts_with($href,'/')&&!str_starts_with($href,'?'))return $href;
        if(str_starts_with($href,'//'))return $href;
        $parts=parse_url($href);if($parts===false)return $href;
        $path=$parts['path']??$currentPath;[$base]=self::decode($path);
        if(!in_array($base,['/menu/','/manage/dishes/'],true))return $href;
        parse_str($parts['query']??'',$params);
        return self::url($path,$params).(isset($parts['fragment'])?'#'.$parts['fragment']:'');
    }
    public static function html(string $html,string $currentPath):string {
        return preg_replace_callback('~href="([^"<>]*)"~',function($m)use($currentPath){
            $href=html_entity_decode($m[1],ENT_QUOTES|ENT_HTML5,'UTF-8');
            return 'href="'.e(self::link($href,$currentPath)).'"';
        },$html);
    }
}
