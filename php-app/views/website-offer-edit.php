<?php declare(strict_types=1); namespace Annam;
$title=$id?'Edit website discount':'New website discount';
$field=fn(string $key)=>is_string($offer[$key]??null)?$offer[$key]:'';
?>
<a class="o-crumb" href="/manage/offers/">← Website discounts</a>
<form method="post" class="o-form o-card">
  <?= csrf() ?>
  <?php if($error): ?><p class="o-flash o-flash-error" role="alert"><?= e($error) ?></p><?php endif; ?>
  <section><div class="o-grid-form">
    <label class="o-field"><span>Offer name</span><input name="name" maxlength="100" required value="<?= e($field('name')) ?>"></label>
    <label class="o-field"><span>Discount type</span><select name="kind"><option value="percent">Percentage off</option><option value="fixed" <?= $field('kind')==='fixed'?'selected':'' ?>>Fixed amount off each item</option></select></label>
    <label class="o-field"><span>Discount value</span><input name="value" type="number" step="0.01" min="0.01" max="999999.99" required value="<?= e($field('value')) ?>"><small>Enter a percentage or an amount in rupees.</small></label>
    <label class="o-field"><span>Starts on</span><input name="starts_on" type="date" required value="<?= e($field('starts_on')) ?>"></label>
    <label class="o-field"><span>Valid until</span><input name="ends_on" type="date" required value="<?= e($field('ends_on')) ?>"><small>Both dates are included, based on the day the customer places the order.</small></label>
    <?php foreach(['products'=>['Specific products',$items],'categories'=>['Entire categories',$categories]] as $key=>[$label,$options]):
        $selected=is_array($offer[$key]??null)?array_filter($offer[$key],'is_scalar'):[]; ?>
      <label class="o-field"><span><?= e($label) ?></span><select name="<?= e($key) ?>[]" multiple size="8">
        <?php foreach($options as $option): ?><option value="<?= e($option['id']) ?>" <?= in_array((string)$option['id'],array_map('strval',$selected),true)?'selected':'' ?>><?= e($option['name']) ?></option><?php endforeach; ?>
      </select><small>Choose any number. On desktop, hold Ctrl or Command to select several.</small></label>
    <?php endforeach; ?>
    <label class="o-check"><input type="checkbox" name="active" value="1" <?= !empty($offer['active'])?'checked':'' ?>><span class="o-switch-ui" aria-hidden="true"><i></i></span><span>Enabled</span></label>
  </div></section>
  <div class="o-form-bar"><a class="o-btn" href="/manage/offers/">Cancel</a><button class="o-btn o-btn-primary" type="submit">Save discount</button></div>
</form>
