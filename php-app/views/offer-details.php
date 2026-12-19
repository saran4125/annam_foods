<?php declare(strict_types=1); namespace Annam; ?>
<small class="item-offer"><strong><?= e(WebsiteOffers::label($offer)) ?><?php if(isset($offerSaving)): ?> · Save <?= money($offerSaving) ?><?php endif; ?></strong></small>
